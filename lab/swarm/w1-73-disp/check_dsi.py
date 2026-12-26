#!/usr/bin/env python3
"""Checker DSI fail-closed — lane w1-73-disp (kernel 7.3, rodin).

Offline, stdlib apenas. Valida FORMA e aritmetica exata de uma
descricao DSI (timing/link/DSC/proveniencia); nao afirma nenhum
timing real do painel. A matriz canonica e NAO_EXTRAIDO (tudo null):
so a resolucao 1220x2712 e conhecida. Qualquer duvida = FAIL.

Travas do topo (inviolaveis, mesmo com dado completo e consistente):
verdict=BLOCKED, authorizes=false, flashable=false (NAO-FLASHABLE),
hw_executado=0, gates=NAO-RODADO. Dado completo NAO autoriza flash,
merge, DL0 nem escrita no rodin.

Uso: check_dsi.py <arquivo.json> [...]  -> exit 0 se todos PASS.
"""
import json
import re
import sys
from pathlib import Path

SCHEMA = "w1-73-disp/dsi/v1"
LANE = "w1-73-disp"
KERNEL = "7.3"
LARGURA, ALTURA = 1220, 2712
MODOS = ("video", "command")
FONTES = {  # prefixo de proveniencia -> pode apresentar dado hoje?
    "vendor": True,    # overlay/recibo do vendor
    "serie": True,     # serie de patches 0119-0122
    "hw66": True,      # medido no 6.6 (nao transfere sozinho p/ 7.3)
    "binding": False,  # binding e schema, nunca timing
    "datasheet": False,  # datasheet do painel ausente
    "hw73": False,     # medicao HW 7.3 ausente (HW=0)
}
METODOS = ("extracao_overlay", "extracao_serie", "medicao_hw66")
GATES = ("apply", "checkpatch", "dtc", "dtbs_check", "qemu", "hw")
TOPO = {"schema", "lane", "kernel", "verdict", "authorizes", "flashable",
        "hw_executado", "gates", "painel", "dsi", "proveniencia"}
PAINEL = {"largura", "altura"}
DSI = {"estado", "modo", "te_presente", "lanes", "bpc", "dsc",
       "timing", "link", "dsc_params"}
TIMING = {"hfp", "hbp", "hsync", "vfp", "vbp", "vsync",
          "pixel_clock_hz", "refresh_millihz"}
LINK = {"lane_rate_bps", "bpp_x16"}
DSC = {"slice_width", "slice_count", "chunk_size_bytes", "bpp_x16"}
PROV = {"fonte", "metodo", "sha256"}
SHA_RE = re.compile(r"^[0-9a-f]{64}$")
TETO_LANE_BPS = 20_000_000_000  # sanidade do checker, nao dado do painel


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


def validar(doc):
    """Levanta Falha na primeira violacao; retorna None se PASS de forma."""
    _sem_float(doc)
    _chaves(doc, TOPO, "topo")
    if doc["schema"] != SCHEMA:
        raise Falha(f"schema {doc['schema']!r} != {SCHEMA!r}")
    if doc["lane"] != LANE or doc["kernel"] != KERNEL:
        raise Falha("lane/kernel divergentes de w1-73-disp/7.3")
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

    dsi = doc["dsi"]
    _chaves(dsi, DSI, "dsi")
    estado = dsi["estado"]
    if estado not in ("NAO_EXTRAIDO", "EXTRAIDO"):
        raise Falha(f"dsi.estado {estado!r} invalido")
    campos = ["modo", "te_presente", "lanes", "bpc", "dsc",
              "timing", "link", "dsc_params"]
    if estado == "NAO_EXTRAIDO":
        for c in campos:
            if dsi[c] is not None:
                raise Falha(f"NAO_EXTRAIDO mas dsi.{c}={dsi[c]!r} (null honesto)")
        if doc["proveniencia"] is not None:
            raise Falha("NAO_EXTRAIDO nao tem proveniencia (sem dado, sem fonte)")
        return
    # EXTRAIDO: tudo presente ou FAIL (parcial nao e estado nesta lane).
    for c in campos:
        if c == "dsc_params":
            continue
        if dsi[c] is None:
            raise Falha(f"EXTRAIDO mas dsi.{c} e null (parcial = FAIL)")
    if dsi["modo"] not in MODOS:
        raise Falha(f"modo {dsi['modo']!r} fora de {MODOS}")
    te = _bool(dsi["te_presente"], "te_presente")
    if dsi["modo"] == "command" and not te:
        raise Falha("command exige te_presente=true nesta lane")
    if dsi["modo"] == "video" and te:
        raise Falha("video com te_presente=true e inconsistente")
    lanes = _int(dsi["lanes"], "lanes", 1, 4)
    bpc = _int(dsi["bpc"], "bpc")
    if bpc not in (8, 10):
        raise Falha(f"bpc {bpc} fora de (8, 10)")
    dsc = _bool(dsi["dsc"], "dsc")

    t = dsi["timing"]
    _chaves(t, TIMING, "timing")
    for c in ("hfp", "hbp", "vfp", "vbp"):  # porch zero e legitimo
        _int(t[c], f"timing.{c}", 0, 10000)
    for c in ("hsync", "vsync"):  # sync zero nao
        _int(t[c], f"timing.{c}", 1, 10000)
    pclk = _int(t["pixel_clock_hz"], "pixel_clock_hz", 1)
    refresh = _int(t["refresh_millihz"], "refresh_millihz", 1000, 240000)
    htotal = LARGURA + t["hfp"] + t["hbp"] + t["hsync"]
    vtotal = ALTURA + t["vfp"] + t["vbp"] + t["vsync"]
    if pclk * 1000 != htotal * vtotal * refresh:
        raise Falha("pixel_clock nao fecha millihz exato: "
                    f"{pclk}*1000 != {htotal}*{vtotal}*{refresh}")

    link = dsi["link"]
    _chaves(link, LINK, "link")
    lane_rate = _int(link["lane_rate_bps"], "lane_rate_bps", 1, TETO_LANE_BPS)
    bpp_x16 = _int(link["bpp_x16"], "link.bpp_x16", 1)
    if lane_rate * lanes * 16 < pclk * bpp_x16:
        raise Falha("lane_rate insuficiente: bandwidth DSI nao fecha "
                    f"({lane_rate}*{lanes}*16 < {pclk}*{bpp_x16})")

    if not dsc:
        if dsi["dsc_params"] is not None:
            raise Falha("dsc=false mas dsc_params presente")
        if bpp_x16 != bpc * 48:
            raise Falha(f"sem DSC bpp_x16 tem de ser bpc*48={bpc*48}, veio {bpp_x16}")
    else:
        p = dsi["dsc_params"]
        _chaves(p, DSC, "dsc_params")
        sw = _int(p["slice_width"], "slice_width", 1, LARGURA)
        sc = _int(p["slice_count"], "slice_count", 1)
        if sc != -(-LARGURA // sw):
            raise Falha(f"slice_count {sc} != ceil({LARGURA}/{sw})")
        if _int(p["bpp_x16"], "dsc.bpp_x16", 1) != bpp_x16:
            raise Falha("bpp_x16 do DSC diverge do link")
        if bpp_x16 < bpc * 16:
            raise Falha("razao DSC > 3:1 proibida (bpp_x16 < bpc*16)")
        if bpp_x16 >= bpc * 48:
            raise Falha("DSC sem compressao (bpp_x16 >= bpc*48)")
        chunk = -(-sw * bpp_x16 // 128)
        if _int(p["chunk_size_bytes"], "chunk_size_bytes", 1) != chunk:
            raise Falha(f"chunk_size_bytes != ceil(slice_width*bpp_x16/128)={chunk}")

    prov = doc["proveniencia"]
    _chaves(prov, PROV, "proveniencia")
    fonte = prov["fonte"]
    if fonte not in FONTES:
        raise Falha(f"fonte {fonte!r} desconhecida")
    if not FONTES[fonte]:
        if fonte == "binding":
            raise Falha("binding e schema, nunca fonte de timing/DSI")
        raise Falha(f"fonte ausente ({fonte}) nao apresenta dado hoje")
    if prov["metodo"] not in METODOS:
        raise Falha(f"metodo {prov['metodo']!r} fora de {METODOS}")
    esperado = {"vendor": "extracao_overlay", "serie": "extracao_serie",
                "hw66": "medicao_hw66"}[fonte]
    if prov["metodo"] != esperado:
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
        print("uso: check_dsi.py <arquivo.json> [...]", file=sys.stderr)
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
