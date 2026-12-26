#!/usr/bin/env python3
"""Checker de fusao/quorum DSI fail-closed — lane w4-73-disp4 (7.3, rodin).

Offline, stdlib apenas. A w1-73-disp validava a descricao DSI completa
de UMA fonte (parcial = FAIL) e deixou "parcial/fusao/quorum" para as
lanes posteriores; a w3-73-disp3 fez a fusao da SEQUENCIA. Esta lane faz
a fusao do outro dominio: timing/link/DSC. Cada fonte apresenta uma
observacao PARCIAL (qualquer subconjunto nao-vazio de modo/te/lanes/
bpc/dsc/timing/link/dsc_params) e o checker RECALCULA a fusao: o
`resultado` declarado tem de ser exatamente o recalculado.

Nao afirma nenhum timing/modo/lane real do painel: a matriz canonica e
SEM_FONTES com tudo null (so 1220x2712 e conhecido) e as fixtures com
dado sao sinteticas de forma. Quorum >=2, teto de 20 Gbps/lane e razao
DSC <=3:1 sao politica de sanidade herdada da w1, nao dado do painel;
se a extracao real divergir, a lane e revisada com a fonte na mao —
nunca se forca o dado a caber.

Travas do topo (inviolaveis, mesmo com QUORUM completo e coerente):
verdict=BLOCKED, authorizes=false, flashable=false (NAO-FLASHABLE),
hw_executado=0, gates=NAO-RODADO. Quorum NAO autoriza flash, merge,
DL0 nem escrita no rodin.

Uso: check_fusao_dsi.py <arquivo.json> [...]  -> exit 0 se todos PASS.
"""
import json
import re
import sys
from pathlib import Path

SCHEMA = "w4-73-disp4/fusao-dsi/v1"
LANE = "w4-73-disp4"
KERNEL = "7.3"
LARGURA, ALTURA = 1220, 2712
MODOS = ("video", "command")
FONTES = {  # fonte -> (pode apresentar parcial hoje?, metodo exigido)
    "vendor": (True, "extracao_overlay"),
    "serie": (True, "extracao_serie"),
    "hw66": (True, "medicao_hw66"),  # medido no 6.6, nao transfere p/ 7.3
    "binding": (False, None),    # binding e schema, nunca timing
    "datasheet": (False, None),  # datasheet do painel ausente
    "hw73": (False, None),       # medicao HW 7.3 ausente (HW=0)
}
GATES = ("apply", "checkpatch", "dtc", "dtbs_check", "qemu", "hw")
CAMPOS = ("modo", "te_presente", "lanes", "bpc", "dsc",
          "timing", "link", "dsc_params")
TOPO = {"schema", "lane", "kernel", "verdict", "authorizes", "flashable",
        "hw_executado", "gates", "painel", "fontes", "resultado"}
PAINEL = {"largura", "altura"}
FONTE = {"fonte", "metodo", "sha256", "parcial"}
RESULTADO = {"estado", "conflitos"} | set(CAMPOS)
TIMING = {"hfp", "hbp", "hsync", "vfp", "vbp", "vsync",
          "pixel_clock_hz", "refresh_millihz"}
LINK = {"lane_rate_bps", "bpp_x16"}
DSC = {"slice_width", "slice_count", "chunk_size_bytes", "bpp_x16"}
SHA_RE = re.compile(r"^[0-9a-f]{64}$")
TETO_LANE_BPS = 20_000_000_000  # sanidade do checker, nao dado do painel
QUORUM_MIN = 2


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


def _validar_timing(t, nome):
    _chaves(t, TIMING, nome)
    for c in ("hfp", "hbp", "vfp", "vbp"):  # porch zero e legitimo
        _int(t[c], f"{nome}.{c}", 0, 10000)
    for c in ("hsync", "vsync"):  # sync zero nao
        _int(t[c], f"{nome}.{c}", 1, 10000)
    pclk = _int(t["pixel_clock_hz"], f"{nome}.pixel_clock_hz", 1)
    refresh = _int(t["refresh_millihz"], f"{nome}.refresh_millihz", 1000, 240000)
    htotal = LARGURA + t["hfp"] + t["hbp"] + t["hsync"]
    vtotal = ALTURA + t["vfp"] + t["vbp"] + t["vsync"]
    if pclk * 1000 != htotal * vtotal * refresh:
        raise Falha(f"{nome}: pixel_clock nao fecha millihz exato: "
                    f"{pclk}*1000 != {htotal}*{vtotal}*{refresh}")


def _validar_link(link, nome):
    _chaves(link, LINK, nome)
    _int(link["lane_rate_bps"], f"{nome}.lane_rate_bps", 1, TETO_LANE_BPS)
    _int(link["bpp_x16"], f"{nome}.bpp_x16", 1)


def _validar_dsc_params(p, nome):
    _chaves(p, DSC, nome)
    sw = _int(p["slice_width"], f"{nome}.slice_width", 1, LARGURA)
    if _int(p["slice_count"], f"{nome}.slice_count", 1) != -(-LARGURA // sw):
        raise Falha(f"{nome}.slice_count != ceil({LARGURA}/{sw})")
    bpp = _int(p["bpp_x16"], f"{nome}.bpp_x16", 1)
    chunk = -(-sw * bpp // 128)
    if _int(p["chunk_size_bytes"], f"{nome}.chunk_size_bytes", 1) != chunk:
        raise Falha(f"{nome}.chunk_size_bytes != "
                    f"ceil(slice_width*bpp_x16/128)={chunk}")


def _coerencia(campos):
    """Regras cruzadas aplicaveis a um conjunto de campos nao-null.

    Retorna a lista de violacoes (nomes estaveis). Dentro de uma fonte,
    violacao e FAIL da fonte (contradicao interna); sobre os valores
    FUNDIDOS, violacao e CONFLITO declarado — as fontes, sozinhas,
    estavam coerentes e a combinacao e que nao fecha. Regra so entra
    quando todos os campos que ela le estao presentes: parcial nao
    inventa o campo que falta.
    """
    v = []
    modo, te = campos.get("modo"), campos.get("te_presente")
    if modo is not None and te is not None:
        if (modo == "command") != te:
            v.append("modo_x_te")
    dsc, params = campos.get("dsc"), campos.get("dsc_params")
    if dsc is False and params is not None:
        v.append("dsc_x_params")
    link = campos.get("link")
    if link is not None and params is not None:
        if link["bpp_x16"] != params["bpp_x16"]:
            v.append("bpp_link_x_dsc")
    bpc = campos.get("bpc")
    if bpc is not None and dsc is not None and link is not None:
        bpp = link["bpp_x16"]
        if not dsc and bpp != bpc * 48:
            v.append("bpp_x_bpc_dsc")
        if dsc and not (bpc * 16 <= bpp < bpc * 48):
            # < bpc*16: razao DSC > 3:1; >= bpc*48: DSC sem compressao.
            v.append("bpp_x_bpc_dsc")
    lanes, timing = campos.get("lanes"), campos.get("timing")
    if lanes is not None and timing is not None and link is not None:
        if link["lane_rate_bps"] * lanes * 16 < \
                timing["pixel_clock_hz"] * link["bpp_x16"]:
            v.append("bandwidth")
    return v


def _validar_parcial(p, nome):
    _chaves(p, set(CAMPOS), nome)
    if all(p[c] is None for c in CAMPOS):
        raise Falha(f"{nome}: observacao parcial vazia (tudo null)")
    if p["modo"] is not None and p["modo"] not in MODOS:
        raise Falha(f"{nome}.modo {p['modo']!r} fora de {MODOS}")
    if p["te_presente"] is not None:
        _bool(p["te_presente"], f"{nome}.te_presente")
    if p["lanes"] is not None:
        _int(p["lanes"], f"{nome}.lanes", 1, 4)
    if p["bpc"] is not None and _int(p["bpc"], f"{nome}.bpc") not in (8, 10):
        raise Falha(f"{nome}.bpc {p['bpc']} fora de (8, 10)")
    if p["dsc"] is not None:
        _bool(p["dsc"], f"{nome}.dsc")
    if p["timing"] is not None:
        _validar_timing(p["timing"], f"{nome}.timing")
    if p["link"] is not None:
        _validar_link(p["link"], f"{nome}.link")
    if p["dsc_params"] is not None:
        # Acoplamento estrito: params sem dsc=true na MESMA fonte e
        # contradicao interna, nao voto implicito — quem apresenta
        # params declara o dsc que eles parametrizam.
        if p["dsc"] is not True:
            raise Falha(f"{nome}: dsc_params presente exige dsc=true "
                        "na mesma fonte")
        _validar_dsc_params(p["dsc_params"], f"{nome}.dsc_params")
    violacoes = _coerencia(p)
    if violacoes:
        raise Falha(f"{nome}: contradicao dentro da fonte "
                    f"({', '.join(violacoes)}) — FAIL da fonte, "
                    "nao CONFLITO entre fontes")


def _validar_fontes(fontes):
    if not isinstance(fontes, list):
        raise Falha("fontes: lista obrigatoria")
    vistas, shas = set(), set()
    for i, f in enumerate(fontes):
        nome = f"fontes[{i}]"
        _chaves(f, FONTE, nome)
        fonte = f["fonte"]
        if fonte not in FONTES:
            raise Falha(f"{nome}.fonte {fonte!r} desconhecida")
        pode, metodo = FONTES[fonte]
        if not pode:
            if fonte == "binding":
                raise Falha("binding e schema, nunca fonte de timing/DSI")
            raise Falha(f"fonte ausente ({fonte}) nao apresenta dado hoje")
        if fonte in vistas:
            raise Falha(f"fonte duplicada: {fonte} (quorum falso)")
        vistas.add(fonte)
        if f["metodo"] != metodo:
            raise Falha(f"{nome}.metodo {f['metodo']!r} nao casa com "
                        f"fonte {fonte!r} (esperado {metodo!r})")
        if not isinstance(f["sha256"], str) or not SHA_RE.match(f["sha256"]):
            raise Falha(f"{nome}.sha256 tem de ser 64 hex minusculo")
        if f["sha256"] in shas:
            raise Falha("sha256 duplicado entre fontes (quorum falso com "
                        "o mesmo artefato)")
        shas.add(f["sha256"])
        _validar_parcial(f["parcial"], f"{nome}.parcial")


def fundir(fontes):
    """Recalcula a fusao. Pressupoe fontes ja validadas.

    Quorum por campo: so funde com >=2 fontes independentes concordando
    EXATAMENTE (objetos timing/link/dsc_params comparam inteiros).
    Quorum nao e maioria: 2 contra 1 e CONFLITO, nao vitoria dos 2 —
    qualquer campo com >=2 valores distintos nao-null conflita.
    Conflito (de campo ou cruzado sobre os fundidos) zera o resultado:
    estado CONFLITO, lista exata, todos os campos de dado null.
    """
    fundido = {c: None for c in CAMPOS}
    conflitos = []
    for c in CAMPOS:
        valores = []
        for f in fontes:
            v = f["parcial"][c]
            if v is not None and v not in valores:
                valores.append(v)
        if len(valores) > 1:
            conflitos.append(c)
        elif valores:
            votos = sum(1 for f in fontes if f["parcial"][c] == valores[0])
            if votos >= QUORUM_MIN:
                fundido[c] = valores[0]
    # Cruzados sobre os fundidos. Com no maximo 3 fontes e quorum 2, um
    # cruzado de 2 campos (modo_x_te, bpp_link_x_dsc, dsc_x_params) e
    # inalcancavel sem contradicao interna (2+2 votos em 3 fontes se
    # sobrepoem numa fonte, que ja teria dado FAIL); os alcancaveis sao
    # os de 3 campos (bandwidth, bpp_x_bpc_dsc), distribuindo os votos
    # em pares. Todos sao checados mesmo assim: fail-closed nao depende
    # dessa contagem continuar valendo.
    if not conflitos:
        conflitos = _coerencia(fundido)
    if conflitos:
        return {"estado": "CONFLITO", "conflitos": sorted(conflitos),
                **{c: None for c in CAMPOS}}
    if not fontes:
        estado = "SEM_FONTES"
    else:
        obrigatorios = ["modo", "te_presente", "lanes", "bpc", "dsc",
                        "timing", "link"]
        if fundido["dsc"] is True:
            obrigatorios.append("dsc_params")
        completo = all(fundido[c] is not None for c in obrigatorios)
        # dsc=false fundido exige params null (garantido pelo acoplamento
        # + coerencia); dsc nao-fundido tambem nao e QUORUM.
        estado = "QUORUM" if completo else "PARCIAL"
    return {"estado": estado, "conflitos": [], **fundido}


def validar(doc):
    """Levanta Falha na primeira violacao; retorna None se PASS de forma."""
    _sem_float(doc)
    _chaves(doc, TOPO, "topo")
    if doc["schema"] != SCHEMA:
        raise Falha(f"schema {doc['schema']!r} != {SCHEMA!r}")
    if doc["lane"] != LANE or doc["kernel"] != KERNEL:
        raise Falha("lane/kernel divergentes de w4-73-disp4/7.3")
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

    _validar_fontes(doc["fontes"])
    _chaves(doc["resultado"], RESULTADO, "resultado")
    esperado = fundir(doc["fontes"])
    declarado = doc["resultado"]
    if declarado != esperado:
        for chave in ("estado", "conflitos") + CAMPOS:
            if declarado[chave] != esperado[chave]:
                raise Falha(
                    f"resultado diverge do recalculado em {chave}: "
                    f"declarado {declarado[chave]!r} != "
                    f"recalculado {esperado[chave]!r} "
                    f"(estado recalculado {esperado['estado']}, "
                    f"conflitos {esperado['conflitos']})")
        raise Falha("resultado diverge do recalculado")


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
        print("uso: check_fusao_dsi.py <arquivo.json> [...]", file=sys.stderr)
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
