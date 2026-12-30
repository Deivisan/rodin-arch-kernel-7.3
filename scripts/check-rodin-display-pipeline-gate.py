#!/usr/bin/env python3
"""Fail-closed checker: rodin display pipeline gate (lane03-display).

Prova, sem compilar kernel nem tocar HW:
 1. gate DDP (mutex/ovl/dsc/dsi/panel) existe no header DSI,
    exige described+measured+enabled+hw_authorized e geometria
    exata 1220x2712, bits desconhecidos = -EINVAL;
 2. modeset/backlight/power retornam -EPERM por construcao
    (corpo brace-matched, unico return, sem chamada de HW);
 3. probe chama o gate com estado disabled/nao-medido/
    nao-autorizado e trata gate aberto como -EINVAL, antes de
    adquirir clock/PHY; recusa final segue -ENODEV;
 4. bindings display fortes: unevaluatedProperties: false,
    status const disabled, compatible items const/enum, filhos
    panel1@0/panel2@1/panel@0 do DSI constrangidos (nada de
    `type: object` pelado), pareamento compatible/reg do LCM,
    display-timings/backlight proibidos.

Exit 0 PASS, 1 violacao, 2 entrada ilegivel (fail-closed).
Uso: check-rodin-display-pipeline-gate.py [--root DIR]
NAO-FLASHABLE, HW=0: este checker nao autoriza nada.
"""
import re
import sys
from pathlib import Path

DRV = "drivers/gpu/drm/mediatek"
BIND = "Documentation/devicetree/bindings/display"
FILES = {
    "c": f"{DRV}/mtk_dsi_mt6899.c",
    "h": f"{DRV}/mtk_dsi_mt6899.h",
    "dsi_yaml": f"{BIND}/mediatek,mt6899-dsi.yaml",
    "pipe_yaml": f"{BIND}/mediatek,mt6899-disp-pipeline.yaml",
    "lcm_yaml": f"{BIND}/panel/xiaomi,rodin-o10-lcm.yaml",
    "o10_yaml": f"{BIND}/panel/xiaomi,rodin-o10.yaml",
}
FORBIDDEN = ("writel", "writeb", "writew", "ioremap", "clk_prepare",
             "clk_enable", "phy_init", "phy_power_on", "regulator_",
             "backlight_device_register", "drm_bridge_attach",
             "mipi_dsi_", "EXPORT_SYMBOL", "gpio_")


def strip_comments(text):
    # Splice do cpp (fase 2) some antes de tokenizar:
    # ret<BS><NL>urn 0; no topo do gate abria o pipeline
    # sem entrar na lista exata de returns. Juntar os
    # splices primeiro expoe o return as checagens e
    # mantem splice em // como comentario, igual ao cpp.
    text = text.replace("\\\r\n", "").replace("\\\n", "")
    out, i, n = [], 0, len(text)
    while i < n:
        if text.startswith("/*", i):
            j = text.find("*/", i + 2)
            if j < 0:
                break
            out.append(" ")
            i = j + 2
        elif text.startswith("//", i):
            j = text.find("\n", i)
            if j < 0:
                break
            i = j
        elif text[i] in "\"'":
            q = text[i]
            j = i + 1
            while j < n and text[j] != q:
                j += 2 if text[j] == "\\" else 1
            out.append(text[i:j + 1])
            i = j + 1
        else:
            out.append(text[i])
            i += 1
    return "".join(out)


def func_body(code, name):
    """Corpo brace-matched da definicao de `name`, ou None."""
    m = re.search(r"\b" + re.escape(name) + r"\s*\([^)]*\)\s*\{",
                  code, re.S)
    if not m:
        return None
    depth, i = 1, m.end()
    while i < len(code) and depth:
        depth += {"{": 1, "}": -1}.get(code[i], 0)
        i += 1
    return code[m.end():i - 1] if not depth else None


def check_texts(texts):
    """Pure core (mutation-testable in memory, no filesystem)."""
    errs = []
    code = strip_comments(texts["c"])
    hcode = strip_comments(texts["h"])

    # 1. Gate no header: geometria, estagios, condicoes.
    for pat in (r"#define RODIN_DISP_PANEL_WIDTH\s+1220(?![0-9])",
                r"#define RODIN_DISP_PANEL_HEIGHT\s+2712(?![0-9])",
                r"RODIN_DISP_STAGE_MUTEX\b", r"RODIN_DISP_STAGE_OVL\b",
                r"RODIN_DISP_STAGE_DSC\b", r"RODIN_DISP_STAGE_DSI\b",
                r"RODIN_DISP_STAGE_PANEL\b",
                r"stages_described != RODIN_DISP_STAGE_ALL",
                r"stages_measured != RODIN_DISP_STAGE_ALL",
                r"stages_enabled != RODIN_DISP_STAGE_ALL",
                r"!s->hw_authorized",
                r"~RODIN_DISP_STAGE_ALL",
                r"panel_width != RODIN_DISP_PANEL_WIDTH",
                r"panel_height != RODIN_DISP_PANEL_HEIGHT"):
        if not re.search(pat, hcode):
            errs.append(f"header sem gate {pat!r}")
    m = re.search(r"#define RODIN_DISP_STAGE_ALL\b(.*?)(?=\n\n|\nstruct )",
                  hcode, re.S)
    if not m:
        errs.append("RODIN_DISP_STAGE_ALL ausente")
    else:
        for stage in ("MUTEX", "OVL", "DSC", "DSI", "PANEL"):
            if f"RODIN_DISP_STAGE_{stage}" not in m.group(1):
                errs.append(f"RODIN_DISP_STAGE_ALL sem {stage}")
    # Nome do estagio em ALL nao basta: sem fixar BIT(n), aliasar
    # PANEL=BIT(0) (== MUTEX) encolhe ALL p/ 0xf e o gate abre sem
    # bit de painel proprio. Exige BIT exato, define unico, sem
    # #undef/redefinicao posterior escondendo o alias.
    for stage, bit in (("MUTEX", 0), ("OVL", 1), ("DSC", 2),
                       ("DSI", 3), ("PANEL", 4)):
        name = f"RODIN_DISP_STAGE_{stage}"
        if len(re.findall(r"(?m)^\s*#\s*define\s+" + name + r"\b",
                          hcode)) != 1:
            errs.append(f"{name} define != 1 (redefinicao/alias)")
        if not re.search(r"(?m)^\s*#\s*define\s+" + name +
                         r"\s+BIT\(" + str(bit) + r"\)\s*$", hcode):
            errs.append(f"{name} != BIT({bit}) exato (alias de estagio)")
    if re.search(r"(?m)^\s*#\s*undef\s+RODIN_DISP_STAGE_", hcode):
        errs.append("header com #undef RODIN_DISP_STAGE_* (alias)")
    gate = func_body(hcode, "rodin_disp_pipeline_gate")
    if gate is None:
        errs.append("rodin_disp_pipeline_gate ausente/desbalanceado")
    else:
        # Contar literais nao basta: `return (0);` (ou 0x0/ternario)
        # extra no topo abre o gate p/ qualquer estado nao-nulo e
        # passava, pois "return 0;" seguia unico e as recusas
        # viravam codigo morto. Exige a lista exata, em ordem, de
        # todos os returns (como ops/probe) e sem goto p/ o
        # return 0 final saltando as recusas.
        gate_returns = [re.sub(r"\s+", "", r) for r in
                        re.findall(r"\breturn\s+([^;]+);", gate)]
        if gate_returns != ["-EINVAL"] * 5 + ["-EPERM", "-EPERM", "0"]:
            errs.append(f"gate returns {gate_returns!r} != "
                        "[-EINVAL x5, -EPERM x2, 0] (fail-open)")
        if re.search(r"\bgoto\b", gate):
            errs.append("gate com goto (salta recusas, fail-open)")
        # Atomos soltos nao bastam: a recusa tem de ser a disjuncao
        # exata dentro do gate. Com && entre os atomos, um unico
        # estagio faltante (demais completos+autorizado) cairia no
        # return 0 (fail-open parcial) e o checker antigo aprovava.
        gate_norm = re.sub(r"\s+", " ", gate)
        for pat in (
            r"if \(s->panel_width != RODIN_DISP_PANEL_WIDTH \|\| "
            r"s->panel_height != RODIN_DISP_PANEL_HEIGHT\) "
            r"return -EPERM;",
            r"if \(s->stages_described != RODIN_DISP_STAGE_ALL \|\| "
            r"s->stages_measured != RODIN_DISP_STAGE_ALL \|\| "
            r"s->stages_enabled != RODIN_DISP_STAGE_ALL \|\| "
            r"!s->hw_authorized\) return -EPERM;",
        ):
            if not re.search(pat, gate_norm):
                errs.append(f"gate sem recusa disjuntiva exata {pat!r}")
        # Sem codigo morto/preprocessador escondendo as recusas:
        # #if 0 / if (0) manteriam atomos+returns no texto com o
        # gate compilado sempre retornando 0.
        if re.search(r"(?m)^\s*#", gate) or \
                re.search(r"\bif\s*\(\s*(0|false)\s*\)", gate):
            errs.append("gate com #if/if(0) (recusa morta, fail-open)")

    # 2. Ops -EPERM por construcao: unico return, sem HW.
    for op in ("rodin_disp_modeset", "rodin_disp_backlight_set",
               "rodin_disp_power_set"):
        body = func_body(hcode, op)
        if body is None:
            errs.append(f"{op} ausente/desbalanceado")
            continue
        returns = [re.sub(r"\s+", "", r) for r in
                   re.findall(r"\breturn\s+([^;]+);", body)]
        if returns != ["-EPERM"]:
            errs.append(f"{op} returns {returns!r} != [-EPERM]")
    for bad in FORBIDDEN:
        if bad in code or bad in hcode:
            errs.append(f"driver/header contem proibido {bad!r}")

    # 3. Probe chama gate fechado antes de clock/PHY.
    pos_gate = code.find("rodin_disp_pipeline_gate(&pipe)")
    if pos_gate < 0:
        errs.append("probe nao chama rodin_disp_pipeline_gate")
    else:
        for later in ("devm_clk_get", "devm_phy_get"):
            p = code.find(later)
            if 0 <= p < pos_gate:
                errs.append(f"{later} antes do gate de pipeline")
    for pat in (r"\.stages_measured = 0(?![0-9])",
                r"\.stages_enabled = 0(?![0-9])",
                r"\.hw_authorized = false",
                r"ret != -EPERM",
                r"rodin_disp_modeset\(&pipe",
                r"rodin_disp_backlight_set\(&pipe",
                r"rodin_disp_power_set\(&pipe"):
        if not re.search(pat, code):
            errs.append(f"probe sem {pat!r}")
    if ".hw_authorized = true" in code:
        errs.append("probe com hw_authorized = true (flip)")
    body = func_body(re.sub(r'"(?:\\.|[^"\\])*"', '""', code),
                     "mtk_dsi_mt6899_probe")
    if body is None:
        errs.append("probe ausente/desbalanceado (fail-closed)")
    else:
        returns = [re.sub(r"\s+", "", r) for r in
                   re.findall(r"\breturn\s+([^;]+);", body)]
        if not returns or returns[-1] != "-ENODEV":
            errs.append(f"ultimo return do probe {returns[-1:]!r} "
                        "!= -ENODEV")
        if any(r in ("0", "(0)") for r in returns):
            errs.append("probe com return 0 (bind sem pipeline)")

    # 4. Bindings fortes, sem compatible inventado.
    for key in ("dsi_yaml", "pipe_yaml", "lcm_yaml", "o10_yaml"):
        y = texts[key]
        if "unevaluatedProperties: false" not in y:
            errs.append(f"{key} sem unevaluatedProperties: false")
        if "additionalProperties: true" in y:
            errs.append(f"{key} com additionalProperties: true")
        if re.search(r"status:\s*\n\s*(const: okay|enum:\s*\n\s*- okay)",
                     y):
            errs.append(f"{key} admite status okay")
        # compatible solto na forma do meta-schema: items com
        # um unico const/enum (const/enum+maxItems mistura
        # escalar/array e reprova no dt-doc-validate).
        if not re.search(r"^  compatible:\n    items:\n"
                         r"      - (const|enum):", y, re.M):
            errs.append(f"{key} compatible fora da forma "
                        "items const/enum (solto/invalido)")
    dsi = texts["dsi_yaml"]
    # Filho pelado = a forma fraca antiga; exige const disabled
    # dentro de cada filho panel.
    if re.search(r"panel[12]?@\d:\s*\n\s*type: object\s*\n\s*\n", dsi):
        errs.append("dsi_yaml com filho panel pelado (type: object)")
    if dsi.count("const: disabled") < 4:
        errs.append("dsi_yaml: filhos panel sem status const disabled")
    for needle in ("const: o10_42_02_0a_dsc_vdo,lcm",
                   "const: o10_36_02_0b_dsc_vdo,lcm",
                   "xiaomi,rodin-o10-42-02-0a",
                   "display-timings: false", "backlight: false"):
        if needle not in dsi:
            errs.append(f"dsi_yaml sem {needle!r}")
    lcm = texts["lcm_yaml"]
    for needle in ("const: o10_42_02_0a_dsc_vdo,lcm",
                   "const: o10_36_02_0b_dsc_vdo,lcm",
                   "display-timings: false", "backlight: false"):
        if needle not in lcm:
            errs.append(f"lcm_yaml sem pareamento/proibicao {needle!r}")
    if not re.search(r"reg:\s*\n\s*const: 0(?![0-9])", lcm) or \
       not re.search(r"reg:\s*\n\s*const: 1(?![0-9])", lcm):
        errs.append("lcm_yaml sem pareamento compatible/reg 0/1")
    pipe = texts["pipe_yaml"]
    for needle in ("const: disabled", "display-timings: false",
                   "backlight: false",
                   "mediatek,mt6899-disp-ovl",
                   "mediatek,mt6899-disp-dsc",
                   "mediatek,mt6899-disp-mutex"):
        if needle not in pipe:
            errs.append(f"pipe_yaml sem {needle!r}")
    return errs


def check(root):
    texts = {}
    for key, rel in FILES.items():
        try:
            texts[key] = (root / rel).read_text()
        except OSError as e:
            return [f"ilegivel: {rel}: {e}"]
    return check_texts(texts)


def main(argv):
    root = Path(".")
    if argv:
        if len(argv) != 2 or argv[0] != "--root":
            print("FAIL uso: [--root DIR] (argumento desconhecido)")
            return 2
        root = Path(argv[1])
    errs = check(root)
    if errs:
        print("FAIL check-rodin-display-pipeline-gate")
        for e in errs:
            print(" -", e)
        return 2 if any(e.startswith("ilegivel") for e in errs) else 1
    print("PASS check-rodin-display-pipeline-gate "
          "(gate -EPERM, bindings fortes, HW=0)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
