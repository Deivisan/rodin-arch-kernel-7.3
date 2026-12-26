#!/usr/bin/env python3
"""Checker de sequencia do painel fail-closed — lane w2-73-disp2 (7.3).

Offline, stdlib apenas. Valida FORMA de uma descricao de power-on/off
do painel rodin (rails, reset, DCS sleep/display, init, TE, backlight):
ordem parcial entre etapas, simetria on/off, flags x etapas, atrasos
inteiros e totais exatos. NAO afirma nenhuma sequencia, rail, atraso
nem comando real do painel: a matriz canonica e NAO_EXTRAIDO (null
honesto, so 1220x2712 conhecido) e as fixtures EXTRAIDO sao sinteticas
de forma. Complementa w1-73-disp (timing/link/DSC), sem repetir timing.

Travas do topo (inviolaveis, mesmo com sequencia completa e coerente):
verdict=BLOCKED, authorizes=false, flashable=false (NAO-FLASHABLE),
hw_executado=0, gates=NAO-RODADO. Sequencia coerente NAO autoriza
flash, merge, DL0, playback nem escrita no rodin. Qualquer duvida=FAIL.

Uso: check_sequencia.py <arquivo.json> [...] -> exit 0 se todos PASS.
"""
import json
import re
import sys
from pathlib import Path

SCHEMA = "w2-73-disp2/sequencia-painel/v1"
LANE = "w2-73-disp2"
KERNEL = "7.3"
LARGURA, ALTURA = 1220, 2712
FONTES = {  # fonte -> pode apresentar dado hoje?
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
        "hw_executado", "gates", "painel", "sequencia", "proveniencia"}
PAINEL = {"largura", "altura"}
SEQUENCIA = {"estado", "te_habilitado", "init_presente", "rails",
             "power_on", "power_off", "total_on_us", "total_off_us"}
PASSO = {"etapa", "atraso_apos_us"}
PROV = {"fonte", "metodo", "sha256"}
SHA_RE = re.compile(r"^[0-9a-f]{64}$")

RAILS_MAX = 3          # teto de sanidade do checker, nao dado do painel
ATRASO_MAX_US = 5_000_000
TOTAL_MAX_US = 20_000_000
ON_OBRIGATORIAS = ("reset_assert", "reset_release", "dcs_sleep_out",
                   "dcs_display_on", "backlight_on")
ON_OPCIONAIS = ("dcs_init", "dcs_te_on")
OFF_OBRIGATORIAS = ("backlight_off", "dcs_display_off", "dcs_sleep_in",
                    "reset_assert_off")
OFF_OPCIONAIS = ("dcs_te_off",)
# Espera zero nestas etapas e incoerente como forma (politica do
# checker, nao atraso medido do painel): reset/sleep precisam de espera.
ATRASO_POSITIVO = {"reset_assert", "dcs_sleep_out", "dcs_sleep_in",
                   "reset_assert_off"}


class Falha(Exception):
    pass


def _int(v, nome, minimo=None, maximo=None):
    if isinstance(v, bool) or not isinstance(v, int):
        raise Falha(f"{nome}: inteiro obrigatorio (bool/float proibidos), veio {v!r}")
    if minimo is not None and v < minimo:
        raise Falha(f"{nome}: {v} < minimo {minimo}")
    if maximo is not None and v > maximo:
        raise Falha(f"{nome}: {v} > maximo {maximo}")
    return v


def _bool(v, nome):
    if not isinstance(v, bool):
        raise Falha(f"{nome}: bool obrigatorio, veio {v!r}")
    return v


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


def _passos(lista, nome, permitidas):
    """Estrutura de uma lista de passos; retorna (etapas, atrasos)."""
    if not isinstance(lista, list) or not lista:
        raise Falha(f"{nome}: lista nao-vazia obrigatoria")
    etapas, atrasos = [], []
    for i, passo in enumerate(lista):
        _chaves(passo, PASSO, f"{nome}[{i}]")
        etapa = passo["etapa"]
        if etapa not in permitidas:
            raise Falha(f"{nome}[{i}]: etapa desconhecida {etapa!r}")
        if etapa in etapas:
            raise Falha(f"{nome}: etapa duplicada {etapa!r}")
        etapas.append(etapa)
        atrasos.append(_int(passo["atraso_apos_us"],
                            f"{nome}.{etapa}.atraso_apos_us",
                            0, ATRASO_MAX_US))
    return etapas, atrasos


def _antes(etapas, a, b, nome):
    if etapas.index(a) >= etapas.index(b):
        raise Falha(f"ordem {nome}: {a} tem de vir antes de {b}")


def _rails(etapas, sufixo, rails, nome):
    presentes = [e for e in etapas if e.startswith("rail_")]
    esperado = [f"rail_{i}_{sufixo}" for i in range(1, rails + 1)]
    if sorted(presentes) != esperado:
        raise Falha(f"rails {nome}: {sorted(presentes)} != {esperado} "
                    "(sem buraco, simetrico on/off)")


def validar(doc):
    """Levanta Falha na primeira violacao; retorna None se PASS de forma."""
    _sem_float(doc)
    _chaves(doc, TOPO, "topo")
    if doc["schema"] != SCHEMA:
        raise Falha(f"schema {doc['schema']!r} != {SCHEMA!r}")
    if doc["lane"] != LANE or doc["kernel"] != KERNEL:
        raise Falha("lane/kernel divergentes de w2-73-disp2/7.3")
    # Travas do topo: fail-closed, sem excecao por dado completo.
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

    seq = doc["sequencia"]
    _chaves(seq, SEQUENCIA, "sequencia")
    estado = seq["estado"]
    if estado not in ("NAO_EXTRAIDO", "EXTRAIDO"):
        raise Falha(f"sequencia.estado {estado!r} invalido")
    campos = [c for c in SEQUENCIA if c != "estado"]
    if estado == "NAO_EXTRAIDO":
        for c in campos:
            if seq[c] is not None:
                raise Falha(f"NAO_EXTRAIDO mas sequencia.{c}={seq[c]!r} (null honesto)")
        if doc["proveniencia"] is not None:
            raise Falha("NAO_EXTRAIDO nao tem proveniencia (sem dado, sem fonte)")
        return
    # EXTRAIDO: tudo presente ou FAIL (parcial nao e estado nesta lane).
    for c in campos:
        if seq[c] is None:
            raise Falha(f"EXTRAIDO mas sequencia.{c} e null (parcial = FAIL)")
    te = _bool(seq["te_habilitado"], "te_habilitado")
    init = _bool(seq["init_presente"], "init_presente")
    rails = _int(seq["rails"], "rails", 1, RAILS_MAX)

    on_perm = set(ON_OBRIGATORIAS) | set(ON_OPCIONAIS) | {
        f"rail_{i}_on" for i in range(1, RAILS_MAX + 1)}
    off_perm = set(OFF_OBRIGATORIAS) | set(OFF_OPCIONAIS) | {
        f"rail_{i}_off" for i in range(1, RAILS_MAX + 1)}
    on, on_atrasos = _passos(seq["power_on"], "power_on", on_perm)
    off, off_atrasos = _passos(seq["power_off"], "power_off", off_perm)

    for e in ON_OBRIGATORIAS:
        if e not in on:
            raise Falha(f"power_on sem etapa obrigatoria {e!r}")
    for e in OFF_OBRIGATORIAS:
        if e not in off:
            raise Falha(f"power_off sem etapa obrigatoria {e!r}")
    _rails(on, "on", rails, "power_on")
    _rails(off, "off", rails, "power_off")
    # Flags declaradas tem de casar com as etapas presentes.
    if ("dcs_init" in on) != init:
        raise Falha("init_presente diverge da etapa dcs_init em power_on")
    if ("dcs_te_on" in on) != te or ("dcs_te_off" in off) != te:
        raise Falha("te_habilitado diverge das etapas dcs_te_on/off")
    if len(on) != rails + len(ON_OBRIGATORIAS) + init + te:
        raise Falha("power_on: numero de etapas nao fecha com rails/flags")
    if len(off) != rails + len(OFF_OBRIGATORIAS) + te:
        raise Falha("power_off: numero de etapas nao fecha com rails/flags")

    # Ordem parcial power-on: rails/reset antes de sleep-out, init e TE
    # entre reset-release e display-on, backlight por ultimo.
    for i in range(1, rails + 1):
        _antes(on, f"rail_{i}_on", "reset_release", "power_on")
    _antes(on, "reset_assert", "reset_release", "power_on")
    _antes(on, "reset_release", "dcs_sleep_out", "power_on")
    _antes(on, "dcs_sleep_out", "dcs_display_on", "power_on")
    if init:
        _antes(on, "reset_release", "dcs_init", "power_on")
        _antes(on, "dcs_init", "dcs_display_on", "power_on")
    if te:
        _antes(on, "reset_release", "dcs_te_on", "power_on")
        _antes(on, "dcs_te_on", "dcs_display_on", "power_on")
    _antes(on, "dcs_display_on", "backlight_on", "power_on")
    if on[-1] != "backlight_on":
        raise Falha("ordem power_on: backlight_on tem de ser a ultima etapa")
    # Ordem power-off: backlight primeiro, display-off, sleep-in,
    # reset, rails por ultimo (espelho do power-on).
    if off[0] != "backlight_off":
        raise Falha("ordem power_off: backlight_off tem de ser a primeira etapa")
    if te:
        _antes(off, "dcs_te_off", "dcs_display_off", "power_off")
    _antes(off, "backlight_off", "dcs_display_off", "power_off")
    _antes(off, "dcs_display_off", "dcs_sleep_in", "power_off")
    _antes(off, "dcs_sleep_in", "reset_assert_off", "power_off")
    for i in range(1, rails + 1):
        _antes(off, "reset_assert_off", f"rail_{i}_off", "power_off")

    for etapas, atrasos, nome in ((on, on_atrasos, "power_on"),
                                  (off, off_atrasos, "power_off")):
        for etapa, atraso in zip(etapas, atrasos):
            if etapa in ATRASO_POSITIVO and atraso == 0:
                raise Falha(f"{nome}.{etapa}: atraso_apos_us critico nao pode ser 0")
    total_on = _int(seq["total_on_us"], "total_on_us", 1, TOTAL_MAX_US)
    total_off = _int(seq["total_off_us"], "total_off_us", 1, TOTAL_MAX_US)
    if total_on != sum(on_atrasos):
        raise Falha(f"total_on_us {total_on} != soma dos atrasos {sum(on_atrasos)}")
    if total_off != sum(off_atrasos):
        raise Falha(f"total_off_us {total_off} != soma dos atrasos {sum(off_atrasos)}")

    prov = doc["proveniencia"]
    _chaves(prov, PROV, "proveniencia")
    fonte = prov["fonte"]
    if fonte not in FONTES:
        raise Falha(f"fonte {fonte!r} desconhecida")
    if not FONTES[fonte]:
        if fonte == "binding":
            raise Falha("binding e schema, nunca fonte de sequencia do painel")
        raise Falha(f"fonte ausente ({fonte}) nao apresenta dado hoje")
    if prov["metodo"] != METODO_DA_FONTE[fonte]:
        raise Falha(f"metodo {prov['metodo']!r} nao casa com fonte {fonte!r}")
    if not isinstance(prov["sha256"], str) or not SHA_RE.match(prov["sha256"]):
        raise Falha("sha256 tem de ser 64 hex minusculo")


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
        print("uso: check_sequencia.py <arquivo.json> [...]", file=sys.stderr)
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
