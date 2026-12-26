#!/usr/bin/env python3
"""Checker de fusao/quorum da sequencia do painel — lane w3-73-disp3 (7.3).

Offline, stdlib apenas. Complementa w2-73-disp2 (que exigia sequencia
completa de uma fonte so e declarou parcial/fusao/quorum para lane
posterior): aqui cada fonte apresenta uma observacao PARCIAL (flags
te/init, numero de rails, ordem relativa de etapas on/off; sem atrasos,
que seguem da disp2) e o checker RECALCULA a fusao. O `resultado`
declarado tem de ser exatamente o recalculado — quorum inventado,
maioria escondendo conflito e conflito nao declarado sao FAIL.

Regras de fusao (politica do checker, nao dado do painel):
- quorum = >=2 fontes independentes concordando no campo; fonte unica
  nao funde nada (resultado null, estado PARCIAL).
- quorum NAO e maioria: 2 contra 1 e CONFLITO, nao vitoria dos 2.
- conflito entre fontes (escalar divergente, ciclo na ordem fundida,
  flag x etapa ou rails x etapa entre fontes) so passa se declarado:
  estado CONFLITO, `conflitos` exatos e TODOS os campos de dado null
  (fail-closed: conflito zera o resultado, nao vaza verdade parcial).
- ordem fundida so vira lista se >=2 fontes a apresentam, a uniao das
  precedencias determina ordem total, e a uniao esta completa
  (obrigatorias + etapas casando com te/init/rails em quorum);
  ordem incompleta/incomparavel = null (PARCIAL), nunca chute.
- independencia: mesma fonte duas vezes ou mesmo sha256 em duas
  fontes e FAIL (quorum falso com o mesmo artefato).
- contradicao DENTRO de uma fonte e FAIL da fonte, nao CONFLITO.

NAO afirma sequencia/rail/flag real do painel: matriz canonica e
SEM_FONTES (null honesto, so 1220x2712 conhecido) e as fixtures com
dado sao sinteticas de forma.

Travas do topo (inviolaveis, mesmo com QUORUM completo e coerente):
verdict=BLOCKED, authorizes=false, flashable=false (NAO-FLASHABLE),
hw_executado=0, gates=NAO-RODADO. Quorum de forma NAO autoriza
flash, merge, DL0, playback nem escrita no rodin. Qualquer duvida=FAIL.

Uso: check_fusao.py <arquivo.json> [...] -> exit 0 se todos PASS.
"""
import json
import re
import sys
from pathlib import Path

SCHEMA = "w3-73-disp3/fusao-sequencia/v1"
LANE = "w3-73-disp3"
KERNEL = "7.3"
LARGURA, ALTURA = 1220, 2712
FONTES = {  # fonte -> pode apresentar observacao parcial hoje?
    "vendor": True,     # overlay/recibo do vendor
    "serie": True,      # serie de patches 0119-0122
    "hw66": True,       # medido no 6.6 (nao transfere sozinho p/ 7.3)
    "binding": False,   # binding e schema, nunca sequencia do painel
    "datasheet": False,  # datasheet do painel ausente
    "hw73": False,      # medicao HW 7.3 ausente (HW=0)
}
METODO_DA_FONTE = {"vendor": "extracao_overlay", "serie": "extracao_serie",
                   "hw66": "medicao_hw66"}
GATES = ("apply", "checkpatch", "dtc", "dtbs_check", "qemu", "hw")
TOPO = {"schema", "lane", "kernel", "verdict", "authorizes", "flashable",
        "hw_executado", "gates", "painel", "fontes", "resultado"}
PAINEL = {"largura", "altura"}
FONTE = {"fonte", "metodo", "sha256", "parcial"}
PARCIAL = {"te_habilitado", "init_presente", "rails", "ordem_on", "ordem_off"}
RESULTADO = {"estado", "te_habilitado", "init_presente", "rails",
             "ordem_on", "ordem_off", "conflitos"}
ESCALARES = ("te_habilitado", "init_presente", "rails")
SHA_RE = re.compile(r"^[0-9a-f]{64}$")

RAILS_MAX = 3          # teto de sanidade do checker, nao dado do painel
QUORUM_MIN = 2         # fontes independentes concordando por campo
ON_OBRIGATORIAS = ("reset_assert", "reset_release", "dcs_sleep_out",
                   "dcs_display_on", "backlight_on")
ON_OPCIONAIS = ("dcs_init", "dcs_te_on")
OFF_OBRIGATORIAS = ("backlight_off", "dcs_display_off", "dcs_sleep_in",
                    "reset_assert_off")
OFF_OPCIONAIS = ("dcs_te_off",)
ON_PERMITIDAS = set(ON_OBRIGATORIAS) | set(ON_OPCIONAIS) | {
    f"rail_{i}_on" for i in range(1, RAILS_MAX + 1)}
OFF_PERMITIDAS = set(OFF_OBRIGATORIAS) | set(OFF_OPCIONAIS) | {
    f"rail_{i}_off" for i in range(1, RAILS_MAX + 1)}
# Ordem parcial da disp2, como pares (antes, depois) quando ambas presentes.
PARES_ON = [("reset_assert", "reset_release"),
            ("reset_release", "dcs_sleep_out"),
            ("dcs_sleep_out", "dcs_display_on"),
            ("dcs_display_on", "backlight_on"),
            ("reset_release", "dcs_init"), ("dcs_init", "dcs_display_on"),
            ("reset_release", "dcs_te_on"), ("dcs_te_on", "dcs_display_on")] + [
            (f"rail_{i}_on", "reset_release") for i in range(1, RAILS_MAX + 1)]
PARES_OFF = [("backlight_off", "dcs_display_off"),
             ("dcs_display_off", "dcs_sleep_in"),
             ("dcs_sleep_in", "reset_assert_off"),
             ("dcs_te_off", "dcs_display_off")] + [
             ("reset_assert_off", f"rail_{i}_off")
             for i in range(1, RAILS_MAX + 1)]


class Falha(Exception):
    pass


def _chaves(obj, esperado, nome):
    if not isinstance(obj, dict):
        raise Falha(f"{nome}: objeto obrigatorio, veio {type(obj).__name__}")
    if set(obj) != esperado:
        raise Falha(f"{nome}: chaves {sorted(obj)} != {sorted(esperado)}")


def _sem_float(obj, caminho="$"):
    if isinstance(obj, float):
        raise Falha(f"float proibido em {caminho}: {obj!r}")
    if isinstance(obj, dict):
        for k, v in obj.items():
            _sem_float(v, f"{caminho}.{k}")
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            _sem_float(v, f"{caminho}[{i}]")


def _ordem_parcial(lista, nome, permitidas, pares, primeira=None, ultima=None):
    """Ordem relativa observada: subconjunto sem duplicada, respeitando
    a ordem parcial da disp2 entre as etapas presentes."""
    if lista is None:
        return None
    if not isinstance(lista, list) or not lista:
        raise Falha(f"{nome}: lista nao-vazia ou null obrigatoria")
    for etapa in lista:
        if etapa not in permitidas:
            raise Falha(f"{nome}: etapa desconhecida {etapa!r}")
    if len(set(lista)) != len(lista):
        raise Falha(f"{nome}: etapa duplicada em {lista}")
    pos = {e: i for i, e in enumerate(lista)}
    for a, b in pares:
        if a in pos and b in pos and pos[a] >= pos[b]:
            raise Falha(f"ordem {nome}: {a} tem de vir antes de {b}")
    if ultima is not None and ultima in pos and lista[-1] != ultima:
        raise Falha(f"ordem {nome}: {ultima} tem de ser a ultima etapa")
    if primeira is not None and primeira in pos and lista[0] != primeira:
        raise Falha(f"ordem {nome}: {primeira} tem de ser a primeira etapa")
    return lista


def _validar_fonte(f, i):
    nome = f"fontes[{i}]"
    _chaves(f, FONTE, nome)
    fonte = f["fonte"]
    if fonte not in FONTES:
        raise Falha(f"{nome}: fonte {fonte!r} desconhecida")
    if not FONTES[fonte]:
        if fonte == "binding":
            raise Falha("binding e schema, nunca fonte de sequencia do painel")
        raise Falha(f"fonte ausente ({fonte}) nao apresenta dado hoje")
    if f["metodo"] != METODO_DA_FONTE[fonte]:
        raise Falha(f"{nome}: metodo {f['metodo']!r} nao casa com fonte {fonte!r}")
    if not isinstance(f["sha256"], str) or not SHA_RE.match(f["sha256"]):
        raise Falha(f"{nome}: sha256 tem de ser 64 hex minusculo")
    p = f["parcial"]
    _chaves(p, PARCIAL, f"{nome}.parcial")
    for campo in ("te_habilitado", "init_presente"):
        if p[campo] is not None and not isinstance(p[campo], bool):
            raise Falha(f"{nome}.parcial.{campo}: bool ou null obrigatorio")
    rails = p["rails"]
    if rails is not None and (isinstance(rails, bool)
                              or not isinstance(rails, int)
                              or not 1 <= rails <= RAILS_MAX):
        raise Falha(f"{nome}.parcial.rails: inteiro 1..{RAILS_MAX} ou null")
    _ordem_parcial(p["ordem_on"], f"{nome}.parcial.ordem_on",
                   ON_PERMITIDAS, PARES_ON, ultima="backlight_on")
    _ordem_parcial(p["ordem_off"], f"{nome}.parcial.ordem_off",
                   OFF_PERMITIDAS, PARES_OFF, primeira="backlight_off")
    if all(p[c] is None for c in PARCIAL):
        raise Falha(f"{nome}: observacao parcial vazia (tudo null)")
    # Contradicao dentro da propria fonte = FAIL da fonte.
    on, off = p["ordem_on"] or [], p["ordem_off"] or []
    if p["te_habilitado"] is False and ("dcs_te_on" in on or "dcs_te_off" in off):
        raise Falha(f"{nome}: te_habilitado=false mas etapa TE na propria ordem")
    if p["init_presente"] is False and "dcs_init" in on:
        raise Falha(f"{nome}: init_presente=false mas dcs_init na propria ordem")
    if rails is not None:
        for etapa in on + off:
            if etapa.startswith("rail_") and int(etapa.split("_")[1]) > rails:
                raise Falha(f"{nome}: {etapa} alem de rails={rails} na propria fonte")


def _fundir_ordem(ordens, obrigatorias, etapas_esperadas):
    """(ordem_total_ou_None, houve_ciclo). So funde com quorum de fontes,
    ordem total determinada e uniao completa == etapas_esperadas."""
    etapas = set()
    antes = set()  # pares (a, b): a precede b em alguma fonte
    for ordem in ordens:
        etapas.update(ordem)
        for i, a in enumerate(ordem):
            for b in ordem[i + 1:]:
                antes.add((a, b))
    # Fechamento transitivo: precedencia via etapa comum as duas fontes
    # tambem compara (e tambem fecha ciclo).
    mudou = True
    while mudou:
        mudou = False
        for a, b in list(antes):
            for c, d in list(antes):
                if b == c and (a, d) not in antes:
                    antes.add((a, d))
                    mudou = True
    if any((a, a) in antes for a in etapas):
        return None, True
    if len(ordens) < QUORUM_MIN or etapas != set(etapas_esperadas):
        return None, False
    # Ordem total: todo par distinto comparavel pelas precedencias.
    for a in etapas:
        for b in etapas:
            if a != b and (a, b) not in antes and (b, a) not in antes:
                return None, False
    return sorted(etapas, key=lambda e: sum(1 for x in etapas
                                            if (x, e) in antes)), False


def fundir(fontes):
    """Recalcula o resultado da fusao a partir das fontes (ja validadas)."""
    vazio = {"te_habilitado": None, "init_presente": None, "rails": None,
             "ordem_on": None, "ordem_off": None}
    if not fontes:
        return {"estado": "SEM_FONTES", **vazio, "conflitos": []}
    conflitos = set()
    fundido = dict(vazio)
    for campo in ESCALARES:
        valores = [f["parcial"][campo] for f in fontes
                   if f["parcial"][campo] is not None]
        if len(set(valores)) > 1:
            conflitos.add(campo)  # divergencia derruba; maioria nao vence
        elif len(valores) >= QUORUM_MIN:
            fundido[campo] = valores[0]
    on_todas = [e for f in fontes for e in (f["parcial"]["ordem_on"] or [])]
    off_todas = [e for f in fontes for e in (f["parcial"]["ordem_off"] or [])]
    # Cruzado entre fontes: flag/rails de uma x etapa observada por outra.
    if any(f["parcial"]["te_habilitado"] is False for f in fontes) and (
            "dcs_te_on" in on_todas or "dcs_te_off" in off_todas):
        conflitos.add("te_habilitado")
    if any(f["parcial"]["init_presente"] is False for f in fontes) \
            and "dcs_init" in on_todas:
        conflitos.add("init_presente")
    rails_vistos = [f["parcial"]["rails"] for f in fontes
                    if f["parcial"]["rails"] is not None]
    if rails_vistos and any(
            e.startswith("rail_") and int(e.split("_")[1]) > min(rails_vistos)
            for e in on_todas + off_todas):
        conflitos.add("rails")
    # Ordem: so funde completa e casando com escalares em quorum.
    te, init, rails = (fundido["te_habilitado"], fundido["init_presente"],
                       fundido["rails"])
    esperado_on = esperado_off = None
    if te is not None and init is not None and rails is not None:
        esperado_on = list(ON_OBRIGATORIAS) + [f"rail_{i}_on"
                                               for i in range(1, rails + 1)]
        esperado_off = list(OFF_OBRIGATORIAS) + [f"rail_{i}_off"
                                                 for i in range(1, rails + 1)]
        if init:
            esperado_on.append("dcs_init")
        if te:
            esperado_on.append("dcs_te_on")
            esperado_off.append("dcs_te_off")
    for campo, ordens, esperado in (
            ("ordem_on", [f["parcial"]["ordem_on"] for f in fontes
                          if f["parcial"]["ordem_on"] is not None],
             esperado_on),
            ("ordem_off", [f["parcial"]["ordem_off"] for f in fontes
                           if f["parcial"]["ordem_off"] is not None],
             esperado_off)):
        ordem, ciclo = _fundir_ordem(ordens, None, esperado or [])
        if ciclo:
            conflitos.add(campo)
        elif esperado is not None:
            fundido[campo] = ordem
    if conflitos:
        return {"estado": "CONFLITO", **vazio, "conflitos": sorted(conflitos)}
    estado = "QUORUM" if all(fundido[c] is not None for c in RESULTADO
                             if c not in ("estado", "conflitos")) else "PARCIAL"
    return {"estado": estado, **fundido, "conflitos": []}


def validar(doc):
    """Levanta Falha na primeira violacao; retorna None se PASS de forma."""
    _sem_float(doc)
    _chaves(doc, TOPO, "topo")
    if doc["schema"] != SCHEMA:
        raise Falha(f"schema {doc['schema']!r} != {SCHEMA!r}")
    if doc["lane"] != LANE or doc["kernel"] != KERNEL:
        raise Falha("lane/kernel divergentes de w3-73-disp3/7.3")
    # Travas do topo: fail-closed, sem excecao por quorum completo.
    if doc["verdict"] != "BLOCKED":
        raise Falha(f"verdict {doc['verdict']!r} != BLOCKED (fail-closed)")
    if doc["authorizes"] is not False:
        raise Falha("authorizes tem de ser false (fail-closed)")
    if doc["flashable"] is not False:
        raise Falha("flashable tem de ser false: NAO-FLASHABLE")
    if doc["hw_executado"] != 0 or isinstance(doc["hw_executado"], bool):
        raise Falha("hw_executado tem de ser 0 (HW0 nesta lane)")
    _chaves(doc["gates"], set(GATES), "gates")
    for g in GATES:
        if doc["gates"][g] != "NAO-RODADO":
            raise Falha(f"gate {g}={doc['gates'][g]!r}: so NAO-RODADO nesta lane")
    _chaves(doc["painel"], PAINEL, "painel")
    if doc["painel"]["largura"] != LARGURA or doc["painel"]["altura"] != ALTURA:
        raise Falha(f"painel tem de ser {LARGURA}x{ALTURA} (unico dado conhecido)")
    fontes = doc["fontes"]
    if not isinstance(fontes, list):
        raise Falha("fontes: lista obrigatoria")
    for i, f in enumerate(fontes):
        _validar_fonte(f, i)
    ids = [f["fonte"] for f in fontes]
    if len(set(ids)) != len(ids):
        raise Falha(f"fonte duplicada {ids}: quorum exige fontes distintas")
    shas = [f["sha256"] for f in fontes]
    if len(set(shas)) != len(shas):
        raise Falha("sha256 duplicado entre fontes: mesmo artefato, quorum falso")
    _chaves(doc["resultado"], RESULTADO, "resultado")
    esperado = fundir(fontes)
    if doc["resultado"] != esperado:
        raise Falha(f"resultado declarado {doc['resultado']} != fusao "
                    f"recalculada {esperado} (quorum/conflito nao se inventa)")


def carregar(texto):
    """JSON estrito: chave duplicada e constante nao-JSON sao FAIL."""
    def hook(pairs):
        obj = {}
        for k, v in pairs:
            if k in obj:
                raise Falha(f"chave duplicada no JSON: {k!r}")
            obj[k] = v
        return obj
    try:
        return json.loads(texto, object_pairs_hook=hook,
                          parse_constant=lambda c: (_ for _ in ()).throw(
                              Falha(f"constante proibida: {c}")))
    except Falha:
        raise
    except Exception as e:  # JSON invalido = FAIL, nunca PASS
        raise Falha(f"JSON invalido: {e}") from e


def main(argv):
    if len(argv) < 2:
        print("uso: check_fusao.py <arquivo.json> [...]", file=sys.stderr)
        return 2
    rc = 0
    for nome in argv[1:]:
        try:
            validar(carregar(Path(nome).read_text(encoding="utf-8")))
        except (Falha, OSError) as e:
            print(f"FAIL {nome}: {e}")
            rc = 1
        else:
            print(f"PASS {nome}")
    return rc


if __name__ == "__main__":
    sys.exit(main(sys.argv))
