#!/usr/bin/env python3
"""orch3-05: O10 DSC panels -- vendor facts vs consolidated DTS.

Fail-closed cross-check (exit 0 pass / 1 deviation / 2 unreadable).
Canonical state: timing, DSC params and brightness are NAO_EXTRAIDO
(null honesto) -- vendor/consolidated sources only prove the two
compatible strings (DSC video), gate-ic 4831, comment-only
GPIOs/supplies and live-6.6 1220x2712.  Any live timing/DSC/
brightness property in the DTS, any non-null datum without strict
provenance, or any status flip is FAIL.  Even a fully extracted,
arithmetically consistent matrix stays BLOCKED.  NAO-FLASHABLE:
authorises no flash/reboot/slot/UFS/status flip.
"""
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
DEFAULT_DTS = ("arch/arm64/boot/dts/mediatek/mt6899-rodin.dts")
DEFAULT_DPHY = ("arch/arm64/boot/dts/mediatek/mt6899-mipi-dphy.dtsi")

PAINEIS = [
    ("rodin_42_02_0a_dsc_vdo", "panel1@0",
     "o10_42_02_0a_dsc_vdo,lcm", 0),
    ("rodin_36_02_0b_dsc_vdo", "panel2@1",
     "o10_36_02_0b_dsc_vdo,lcm", 1),
]
# Live props that would claim unextracted timing/DSC/brightness or a
# provider that does not exist in 7.3 yet (0119-0122 BLOCKED).
# Exception (noite-2142 lane09, 0121 retarget): clocks/clock-names/
# phys/phy-names live ONLY with exact pinned values on disabled dsi0
# (disabled providers); any other value/duplicate fails below.
PINNED = {
    "clocks": "<&dispsys1_config_clk 29>, <&dispsys1_config_clk 53>, "
              "<&mipi_tx_config0>",
    "clock-names": '"engine", "digital", "hs"',
    "phys": "<&mipi_tx_config0>",
    "phy-names": '"dphy"',
}
FORBIDDEN = {
    "power-domains",
    "iommus", "resets", "dmas", "hactive", "vactive", "hfront-porch",
    "hback-porch", "hsync-len", "vfront-porch", "vback-porch",
    "vsync-len", "clock-frequency", "panel-timing", "display-timings",
    "native-mode", "width-mm", "height-mm", "max-brightness",
    "default-brightness", "brightness", "backlight", "dsc-bpp",
    "slice-width", "slice-height", "chunk-size",
    # DSI/DPHY lanes nao extraidas: endpoints so tem
    # remote-endpoint. Sem ban, data-lanes/lane-polarities com
    # contagens incoerentes (ex. 2 vs 1) passavam. Extracao
    # futura exige pin de coerencia antes de sair daqui.
    "data-lanes", "lane-polarities", "clock-lane",
    "data-clock-lane", "link-frequencies", "num-lanes",
    "dsi-lanes",
}
FORBIDDEN_SUFFIXES = ("-gpios", "-supply", "-supplies")
COMMENT_FACTS = (
    "NAO-FLASHABLE", "0119-0122", "1220x2712",
    "pm-enable-gpios = <&pio 64 0>", "reset-gpios = <&pio 41 0>",
    "dvdd-gpios = <&pio 72 0>", "mi,esd-err-irq-gpio = <&pio 122 0x2002>",
    "vio18-supply = <&mt6368_vio28>", "vibr30-supply =",
    "<&mt6368_vibr>", "gate-ic = <4831>",
)
FONTES = {"vendor": "extracao_overlay", "serie": "extracao_serie",
          "hw66": "medicao_hw66"}


def is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def strict_json(raw):
    def no_dup(pairs):
        out = {}
        for k, v in pairs:
            if k in out:
                raise ValueError(f"duplicate key {k!r}")
            out[k] = v
        return out

    def no_const(c):
        raise ValueError(f"constant {c} forbidden")

    data = json.loads(raw, object_pairs_hook=no_dup,
                      parse_constant=no_const)

    def walk(v, path="$"):
        if isinstance(v, float):
            raise ValueError(f"float at {path}")
        if isinstance(v, dict):
            for k, x in v.items():
                walk(x, f"{path}.{k}")
        elif isinstance(v, list):
            for i, x in enumerate(v):
                walk(x, f"{path}[{i}]")
    walk(data)
    return data


def strip_comments(text):
    text = re.sub(r"/\*.*?\*/",
                  lambda m: "\n" * m.group(0).count("\n"),
                  text, flags=re.S)
    return re.sub(r"//[^\n]*", "", text)


def find_block(text, header):
    ms = list(re.finditer(header + r"\s*\{", text))
    if len(ms) != 1:
        return len(ms), None
    start, depth = ms[0].end(), 1
    for i in range(start, len(text)):
        depth += (text[i] == "{") - (text[i] == "}")
        if depth == 0:
            return 1, text[start:i]
    return 1, None


def prop(body, name):
    m = re.search(r"(?<![\w-])" + re.escape(name) + r"\s*=\s*([^;]+);",
                  body)
    return m.group(1).strip() if m else None


def check_proveniencia(sec, nome, errors):
    p = sec.get("proveniencia")
    if not isinstance(p, dict) or set(p) != {"fonte", "metodo", "sha256"}:
        errors.append(f"{nome}: EXTRAIDO exige proveniencia "
                      "{fonte,metodo,sha256}")
        return
    if FONTES.get(p["fonte"]) != p["metodo"]:
        errors.append(f"{nome}: fonte/metodo nao casam "
                      f"({p['fonte']!r}/{p['metodo']!r}); binding/"
                      "datasheet/hw73 nao apresentam dado")
    if not (isinstance(p["sha256"], str)
            and re.fullmatch(r"[0-9a-f]{64}", p["sha256"])):
        errors.append(f"{nome}: sha256 nao e 64 hex minusculo")


def check_secao(sec, nome, campos, errors):
    """Return True iff EXTRAIDO and shape-valid."""
    if not isinstance(sec, dict) or set(sec) != {"estado",
                                                 "proveniencia",
                                                 *campos}:
        errors.append(f"{nome}: chaves != estado/proveniencia/{campos}")
        return False
    if sec["estado"] == "NAO_EXTRAIDO":
        if sec["proveniencia"] is not None or any(
                sec[c] is not None for c in campos):
            errors.append(f"{nome}: NAO_EXTRAIDO com dado solto")
        return False
    if sec["estado"] != "EXTRAIDO":
        errors.append(f"{nome}: estado invalido {sec['estado']!r}")
        return False
    if any(sec[c] is None for c in campos):
        errors.append(f"{nome}: EXTRAIDO parcial")
        return False
    check_proveniencia(sec, nome, errors)
    return True


def check_matriz(m):
    e = []
    if not isinstance(m, dict):
        return ["matriz nao e objeto"]
    want = {"schema", "lane", "verdict", "authorizes", "flashable",
            "hw_executado", "gates", "base_consolidada",
            "resolucao_live_66", "paineis", "vendor_comentario_apenas",
            "timing", "dsc", "brightness"}
    if set(m) != want:
        e.append(f"matriz: chaves extras/faltando {set(m) ^ want}")
        return e
    if m["schema"] != "orch3-05-panel-o10/v1" or m["lane"] != "orch3-05":
        e.append("schema/lane divergentes")
    if m["verdict"] != "BLOCKED":
        e.append("verdict != BLOCKED")
    if m["authorizes"] is not False or m["flashable"] is not False:
        e.append("authorizes/flashable devem ser false (bool, nao 0/'false')")
    if not is_int(m["hw_executado"]) or m["hw_executado"] != 0:
        e.append("hw_executado != 0 (int)")
    gates = m["gates"]
    if not isinstance(gates, dict) or set(gates) != {
            "apply", "checkpatch", "dtc", "dtbs_check", "qemu", "hw"} \
            or any(v != "NAO-RODADO" for v in gates.values()):
        e.append("gates: os 6 devem ser NAO-RODADO")
    if m["resolucao_live_66"] != {"hactive": 1220, "vactive": 2712}:
        e.append("resolucao_live_66 != 1220x2712")
    if m["vendor_comentario_apenas"] != {
            "pm_enable_gpio": 64, "reset_gpio": 41, "dvdd_gpio": 72,
            "esd_err_irq_gpio": 122, "vio18_uv": 1800000,
            "vibr30_uv": 3000000}:
        e.append("vendor_comentario_apenas diverge do vendor")
    exp = [{"label": l, "node": n, "compatible": c, "reg": r,
            "gate_ic": 4831, "status": "disabled"}
           for l, n, c, r in PAINEIS]
    if m["paineis"] != exp:
        e.append("paineis != 2 candidatos O10 disabled gate-ic 4831")

    t = m["timing"]
    if check_secao(t, "timing", ["hfp", "hbp", "hsync", "vfp", "vbp",
                                 "vsync", "pixel_clock_hz",
                                 "refresh_millihz"], e):
        if not all(is_int(t[c]) for c in t if c not in
                   ("estado", "proveniencia")):
            e.append("timing: campo nao-int")
        elif min(t["hfp"], t["hbp"], t["vfp"], t["vbp"]) < 0 \
                or t["hsync"] <= 0 or t["vsync"] <= 0:
            e.append("timing: porch negativo ou sync zero")
        else:
            ht = 1220 + t["hfp"] + t["hbp"] + t["hsync"]
            vt = 2712 + t["vfp"] + t["vbp"] + t["vsync"]
            if t["pixel_clock_hz"] * 1000 != ht * vt * t["refresh_millihz"]:
                e.append("timing: pclk != htotal*vtotal*refresh (exato)")
            if not 1000 <= t["refresh_millihz"] <= 240000:
                e.append("timing: refresh fora de 1..240 Hz")
    d = m["dsc"]
    if check_secao(d, "dsc", ["bpp_x16", "slice_width", "slice_count",
                              "chunk_size_bytes"], e):
        if not all(is_int(d[c]) for c in d if c not in
                   ("estado", "proveniencia")):
            e.append("dsc: campo nao-int")
        elif d["slice_width"] <= 0 or d["bpp_x16"] <= 0:
            e.append("dsc: slice_width/bpp nao-positivo")
        else:
            # bpc desconhecido: teto 3:1 sobre 10bpc e piso de forma;
            # compressao real exige bpp < 24 (8bpc sem DSC).
            if not 128 <= d["bpp_x16"] < 384:
                e.append("dsc: bpp_x16 fora de [128,384) (razao/compressao)")
            if d["slice_count"] != -(-1220 // d["slice_width"]):
                e.append("dsc: slice_count != ceil(1220/slice_width)")
            if d["chunk_size_bytes"] != -(-d["slice_width"]
                                           * d["bpp_x16"] // 128):
                e.append("dsc: chunk != ceil(slice_width*bpp_x16/128)")
    b = m["brightness"]
    if check_secao(b, "brightness", ["tipo", "max", "default"], e):
        if b["tipo"] not in ("dcs", "pwm", "led"):
            e.append("brightness: tipo invalido")
        if not is_int(b["max"]) or not is_int(b["default"]) \
                or b["max"] <= 0 or not 0 <= b["default"] <= b["max"]:
            e.append("brightness: max/default fora de faixa")
    return e


def check_dts(raw, dphy_raw):
    e = []
    for fact in COMMENT_FACTS:
        if fact not in raw:
            e.append(f"fato vendor ausente do comentario DTS: {fact!r}")
    text = strip_comments(raw)
    if text.count("{") != text.count("}"):
        e.append("chaves desbalanceadas no DTS")
    if len(re.findall(r'status\s*=\s*"okay"\s*;', text)) != 1:
        e.append('DTS: exatamente 1 status="okay" (uart0)')
    n, uart0 = find_block(text, r"&uart0")
    if n != 1 or uart0 is None or prop(uart0, "status") != '"okay"':
        e.append("&uart0 nao e o unico okay")
    n, dsi = find_block(text, r"dsi0:\s*dsi@1420a000")
    if n != 1 or dsi is None:
        return e + [f"dsi0: esperado 1 bloco, achado {n}"]
    if prop(dsi, "compatible") != '"mediatek,mt6899-dsi"' \
            or prop(dsi, "reg") != "<0 0x1420a000 0 0x1000>" \
            or prop(dsi, "interrupts") != \
            "<GIC_SPI 488 IRQ_TYPE_LEVEL_HIGH>":
        e.append("dsi0 compatible/reg/IRQ divergem")
    if prop(dsi, "status") != '"disabled"':
        e.append("dsi0 nao disabled")
    for name, want in PINNED.items():
        hits = re.findall(r"(?<![\w-])" + re.escape(name) +
                          r"\s*=\s*([^;]+);", dsi)
        got = " ".join(hits[0].split()) if len(hits) == 1 else None
        if got != want:
            e.append(f"dsi0 {name} != pin 0121 {want!r} "
                     f"(found {len(hits)}x {got!r})")
    for name in sorted(FORBIDDEN):
        if prop(dsi, name) is not None:
            e.append(f"propriedade viva proibida no dsi0: {name} "
                     "(timing/DSC/brightness/provider nao extraido)")
    for mm in re.finditer(r"([\w-]+)\s*=", dsi):
        if mm.group(1).endswith(FORBIDDEN_SUFFIXES):
            e.append(f"propriedade viva proibida no dsi0: {mm.group(1)}")
    if len(re.findall(r'status\s*=\s*"disabled"\s*;', dsi)) != 3 \
            or re.search(r'status\s*=\s*"okay"', dsi):
        e.append("dsi0: esperado 3 disabled (dsi0+2 paineis), 0 okay")
    for label, node, compat, reg in PAINEIS:
        n, panel = find_block(
            dsi, re.escape(label) + r":\s*" + re.escape(node))
        if n != 1 or panel is None:
            e.append(f"{node}: esperado 1 bloco, achado {n}")
            continue
        if prop(panel, "compatible") != f'"{compat}"' \
                or prop(panel, "reg") != f"<{reg}>" \
                or prop(panel, "gate-ic") != "<4831>" \
                or prop(panel, "status") != '"disabled"':
            e.append(f"{node} compatible/reg/gate-ic/status divergem")
    # MIPI D-PHY: both instances disabled, no okay anywhere.
    dphy = strip_comments(dphy_raw)
    if re.search(r'status\s*=\s*"okay"', dphy):
        e.append("mipi-dphy: status okay proibido")
    for lbl in ("mipi_tx_config0", "mipi_tx_config1"):
        n, blk = find_block(dphy, lbl + r":\s*mipi-tx-config0@\w+")
        if n != 1 or blk is None or prop(blk, "status") != '"disabled"':
            e.append(f"{lbl}: esperado 1 bloco disabled, achado {n}")
    return e


def main(argv):
    args = argv[1:]
    paths = {"--dts": None, "--dphy": None, "--matriz": None}
    i = 0
    while i < len(args):
        if args[i] not in paths or i + 1 >= len(args):
            print(f"FAIL-CLOSED: arg invalido {args[i]!r}",
                  file=sys.stderr)
            return 2
        paths[args[i]] = args[i + 1]
        i += 2
    repo = Path.cwd()
    dts_p = Path(paths["--dts"]) if paths["--dts"] else repo / DEFAULT_DTS
    dphy_p = Path(paths["--dphy"]) if paths["--dphy"] \
        else repo / DEFAULT_DPHY
    mat_p = Path(paths["--matriz"]) if paths["--matriz"] \
        else HERE / "data" / "panel_o10_matriz.json"
    try:
        raw = dts_p.read_text(encoding="utf-8")
        dphy = dphy_p.read_text(encoding="utf-8")
        matriz = strict_json(mat_p.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        print(f"FAIL-CLOSED: entrada ilegivel: {exc}", file=sys.stderr)
        return 2
    if not raw.strip() or not dphy.strip():
        print("FAIL-CLOSED: DTS/dphy vazio", file=sys.stderr)
        return 2
    errors = check_matriz(matriz) + check_dts(raw, dphy)
    if errors:
        for err in errors:
            print(f"FAIL: {err}", file=sys.stderr)
        return 1
    print("PASS orch3-05: 2 paineis O10 DSC disabled, timing/DSC/"
          "brightness NAO_EXTRAIDO, vendor so em comentario, "
          "1 okay (uart0), BLOCKED NAO-FLASHABLE")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
