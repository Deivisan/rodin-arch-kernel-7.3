#!/usr/bin/env python3
"""Fail-closed guard: MT6899 DSI skeleton (rodin 7.3, Onda2/3).

Verifica, sem compilar kernel nem tocar HW:
 1. driver_data validado (mtk_dsi_mt6899_data_valid) ANTES de
    qualquer devm_clk_get/devm_phy_get/platform_get_resource;
 2. probe termina recusando (-ENODEV) e nao escreve registrador,
    nao habilita clock/PHY, nao pede IRQ/regulator/gpio;
 3. offsets vendor exatos, alinhados, dentro do bloco 0x1000,
    static_asserts de stride presentes;
 4. se DTS/defconfig existirem na raiz: dsi@1420a000 disabled e
    CONFIG_DRM_MEDIATEK_DSI_MT6899 not set (nunca =y/=m).

Noite-1050 lane04: substring solta nao prova nada. Antes, trocar
o retorno FINAL do probe p/ `return 0;` passava (o -ENODEV do
driver_data nulo satisfazia a presenca), validacao/clock so em
comentario contavam, e agulha numerica era prefixo
(`!= 32` casava `!= 320`, `!= 115` casava `!= 1150`). Agora as
checagens de codigo rodam sem comentarios, o corpo do probe e
extraido com brace-match e o ultimo return tem que ser -ENODEV
(sem nenhum `return 0` no probe), e agulha numerica exige
fronteira (digito/hex extra = FAIL).
Lote-0394: a lista de retorno zero era so {"0", "(0)"}, entao
`if (dsi->dphy) return 0x0;` antes do -ENODEV final bindava o
esqueleto com sucesso e passava verde. Agora qualquer literal
inteiro zero (0x0, 00, -0, +0, (0x0), false) no probe reprova.
Lote-0419: zero nao-literal escapava igual: `ret = 0; return
ret;` (ou `return !1;`/chamada que retorna 0) antes do -ENODEV
final bindava e passava, pois so literal zero era barrado.
Agora return do probe e allowlist (-ENODEV/-ENOMEM/-EINVAL,
ternario do IRQ, `ret` guardado) e `return ret` so conta com
guarda `if (ret)` ou `ret = PTR_ERR(...)` + dev_err imediatos.

Exit 0 PASS, 1 violacao, 2 entrada ilegivel (fail-closed).
Uso: check-rodin-dsi-mt6899-failclosed.py [--root DIR]
NAO-FLASHABLE, HW=0: este checker nao autoriza nada.
"""
import re
import sys
from pathlib import Path

DRV = "drivers/gpu/drm/mediatek"
EXPECTED_OFFSETS = {
    "MT6899_DSI_REG_CMDQ0": 0xD00, "MT6899_DSI_REG_CMDQ1": 0xD04,
    "MT6899_DSI_REG_VM_CMD_CON": 0x200,
    "MT6899_DSI_REG_VM_CMD_DATA0": 0x208,
    "MT6899_DSI_REG_VM_CMD_DATA10": 0x218,
    "MT6899_DSI_REG_VM_CMD_DATA20": 0x228,
    "MT6899_DSI_REG_VM_CMD_DATA30": 0x238,
    "MT6899_DSI_REG_BASE": 0x1420A000, "MT6899_DSI_REG_SIZE": 0x1000,
}
FORBIDDEN = ("writel", "writeb", "writew", "ioremap", "clk_prepare",
             "clk_enable", "clk_set_rate", "phy_init", "phy_power_on",
             "phy_configure", "regulator_", "request_irq",
             "devm_request_irq", "pm_runtime", "reset_control_",
             "mipi_dsi_", "EXPORT_SYMBOL", "devm_clk_get_optional",
             "devm_phy_optional_get", "gpio_")


def strip_comments(text):
    """Remove /* */ e // preservando strings/chars (clock names)."""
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


def probe_body(code):
    """Corpo (brace-matched) da definicao do probe, ou None."""
    m = re.search(r"\bmtk_dsi_mt6899_probe\s*\(\s*struct\s+"
                  r"platform_device\s*\*\s*pdev\s*\)\s*\{", code)
    if not m:
        return None
    depth, i = 1, m.end()
    while i < len(code) and depth:
        depth += {"{": 1, "}": -1}.get(code[i], 0)
        i += 1
    return code[m.end():i - 1] if not depth else None


def _is_zero_expr(expr):
    """True p/ literal inteiro zero em qualquer grafia C.

    Cobre 0, 0x0, 00 (octal), 0b0, -0/+0, sufixos u/l, parenteses
    externos e `false` (stdbool). Expressao nao-literal (ret,
    -ENODEV, ternario) nao e zero provado aqui: retorna False.
    """
    e = expr.strip()
    while len(e) >= 2 and e[0] == "(" and e[-1] == ")":
        depth, wraps = 0, True
        for i, ch in enumerate(e):
            depth += {"(": 1, ")": -1}.get(ch, 0)
            if depth == 0 and i < len(e) - 1:
                wraps = False
                break
        if not wraps:
            break
        e = e[1:-1].strip()
    if e == "false":
        return True
    m = re.fullmatch(r"[+-]?(0[xX][0-9a-fA-F]+|0[bB][01]+|[0-9]+)"
                     r"[uUlL]*", e)
    if not m:
        return False
    try:
        return int(m.group(1), 0) == 0
    except ValueError:
        return False


def check(root: Path):
    try:
        c = (root / DRV / "mtk_dsi_mt6899.c").read_text()
        h = (root / DRV / "mtk_dsi_mt6899.h").read_text()
    except OSError as e:
        return [f"ilegivel: {e}"]
    dts = root / "arch/arm64/boot/dts/mediatek/mt6899-rodin.dts"
    cfgs = {}
    for cfg in ("arch/arm64/configs/rodin_defconfig",
                "arch/arm64/configs/rodin-73-display-touch.config"):
        p = root / cfg
        if p.exists():
            cfgs[cfg] = p.read_text()
    mini = root / "scripts/ci/mini-build.sh"
    inject = root / "scripts/ci/inject_mt6899_overlay.py"
    return check_texts(c, h, dts.read_text() if dts.exists() else None,
                       cfgs,
                       mini.read_text() if mini.exists() else None,
                       inject.read_text() if inject.exists() else None)


def check_texts(c, h, dts_text=None, cfg_texts=None,
                mini_text=None, inject_text=None):
    """Pure core (mutation-testable in memory, no filesystem)."""
    errs = []
    code = strip_comments(c)
    hcode = strip_comments(h)

    offs = {m.group(1): int(m.group(2), 16) for m in re.finditer(
        r"#define (MT6899_DSI_REG_\w+)\s+(0x[0-9a-fA-F]+)", hcode)}
    if offs != EXPECTED_OFFSETS:
        errs.append(f"offsets != vendor exato: {offs}")
    for name, val in EXPECTED_OFFSETS.items():
        if name.endswith(("_BASE", "_SIZE")):
            continue
        if val % 4 or val + 4 > EXPECTED_OFFSETS["MT6899_DSI_REG_SIZE"]:
            errs.append(f"{name} desalinhado/fora do bloco")

    # Validador puro presente e completo no header (sem comentario,
    # agulha numerica com fronteira: 320/1150 nao casam 32/115).
    for pat in (r"mtk_dsi_mt6899_data_valid\b",
                r"mtk_dsi_mt6899_offset_valid\b",
                r"d->buffer_unit != 32(?![0-9])",
                r"d->sram_unit != 32(?![0-9])",
                r"d->urgent_lo_fifo_us >= d->urgent_hi_fifo_us\b",
                r"d->max_vfp != 0x7ffe(?![0-9a-fA-F])",
                r"d->bubble_rate != 115(?![0-9])",
                r"!d->require_phy_reset\b",
                r"i \* 0x10(?![0-9a-fA-F])"):
        if not re.search(pat, hcode):
            errs.append(f"header sem {pat!r}")

    # Validacao antes de adquirir recurso/clock/PHY; recusa final.
    # Tudo no codigo sem comentarios: padding em /* */ nao conta.
    pos_valid = code.find("mtk_dsi_mt6899_data_valid(dsi->data)")
    if pos_valid < 0:
        errs.append("probe nao chama mtk_dsi_mt6899_data_valid")
    else:
        for later in ("platform_get_resource", "platform_get_irq",
                      "devm_clk_get", "devm_phy_get"):
            p = code.find(later)
            if 0 <= p < pos_valid:
                errs.append(f"{later} antes da validacao do driver_data")
    # Strings apagadas p/ brace-match/returns: "return 0;" ou "{"
    # dentro de dev_err nao e codigo do probe.
    body = probe_body(re.sub(r'"(?:\\.|[^"\\])*"', '""', code))
    if body is None:
        errs.append("probe mtk_dsi_mt6899_probe nao encontrado/"
                    "chaves desbalanceadas (fail-closed)")
    else:
        returns = [re.sub(r"\s+", "", r) for r in
                   re.findall(r"\breturn\s+([^;]+);", body)]
        if not returns or returns[-1] != "-ENODEV":
            errs.append(f"ultimo return do probe {returns[-1:]!r} "
                        f"!= -ENODEV (skeleton nao pode bindar)")
        if any(_is_zero_expr(r) for r in returns):
            errs.append("probe com return 0 (literal zero em "
                        "qualquer grafia; bind de esqueleto "
                        "sem pipeline = fail-open)")
        # Allowlist fail-closed: qualquer outra expressao de
        # return (variavel zerada, !1, 1-1, chamada que pode
        # retornar 0) e sucesso potencial do esqueleto.
        allowed = {"-ENODEV", "-ENOMEM", "-EINVAL",
                   "dsi->irq?dsi->irq:-ENXIO", "ret"}
        bad_returns = [r for r in returns if r not in allowed]
        if bad_returns:
            errs.append(f"return fora da allowlist do probe: "
                        f"{bad_returns!r} (sucesso nao provado "
                        f"negativo = fail-open)")
        guarded_ret = len(re.findall(
            r"if\s*\(\s*ret\s*\)\s*return\s+ret\s*;", body))
        guarded_ret += len(re.findall(
            r"ret\s*=\s*PTR_ERR\([^;]*;\s*"
            r"dev_err\([^;]*;\s*return\s+ret\s*;", body))
        if returns.count("ret") != guarded_ret:
            errs.append(f"return ret sem guarda: "
                        f"{returns.count('ret')} returns, "
                        f"{guarded_ret} guardados (if (ret) ou "
                        f"PTR_ERR imediato); ret pode ser 0")
        if returns.count("-ENODEV") < 2:
            errs.append("probe sem as 2 recusas -ENODEV "
                        "(driver_data nulo + recusa final)")
    if code.count("static_assert(") < 8:
        errs.append(f"static_asserts insuficientes: {code.count('static_assert(')} < 8")
    for bad in FORBIDDEN:
        if bad in c:
            errs.append(f"driver contem proibido {bad!r}")
    for name in ("engine", "digital", "hs"):
        if f'devm_clk_get(dev, "{name}")' not in code:
            errs.append(f"clock {name} nao-obrigatorio/ausente")
    if 'devm_phy_get(dev, "dphy")' not in code:
        errs.append("phy dphy nao-obrigatorio/ausente")
    if '"mediatek,mt6899-dsi"' not in code:
        errs.append("compatible ausente")

    # Lane11: guard de no disabled ANTES de adquirir clock/PHY e
    # provider faltante nomeado em dev_err (defer silencioso nao
    # prova qual provider falta). Remover qualquer um reprova.
    pos_guard = code.find("of_device_is_available(dev->of_node)")
    if pos_guard < 0:
        errs.append("probe sem guard of_device_is_available (fail-open)")
    else:
        for later in ("devm_kzalloc", "devm_clk_get", "devm_phy_get"):
            p = code.find(later)
            if 0 <= p < pos_guard:
                errs.append(f"{later} antes do guard de no disabled")
    for name in ("engine", "digital", "hs"):
        if f"missing {name} clock provider" not in code:
            errs.append(f"sem dev_err nomeando clock {name} faltante")
    if "missing dphy PHY provider" not in code:
        errs.append("sem dev_err nomeando PHY dphy faltante")

    # Lane11: wiring compile-only DSI+DSC no mini-build. Objeto
    # fora de OBJECTS, fonte sem cp, fragmento sem inject ou
    # probe sem assert pos-Image = CI verde sem prova (fail-open
    # por omissao). So checa quando os textos existem na raiz.
    if mini_text is not None:
        for needle in ("\tdrivers/gpu/drm/mediatek/mtk_dsi_mt6899.o\n",
                       "\tdrivers/gpu/drm/mediatek/mtk_disp_dsc_mt6899.o\n",
                       "drivers/gpu/drm/mediatek/mtk_disp_dsc_mt6899.c",
                       "Makefile.mt6899-disp-dsc:drivers/gpu/drm/mediatek",
                       "mtk_dsi_mt6899_probe", "mtk_disp_dsc_mt6899_probe"):
            if needle not in mini_text:
                errs.append(f"mini-build sem wiring {needle.strip()!r}")
    if inject_text is not None:
        for needle in ("Kconfig.mt6899-disp-dsc",
                       "Makefile.mt6899-disp-dsc",
                       "DRM_MEDIATEK_DISP_DSC_MT6899"):
            if needle not in inject_text:
                errs.append(f"inject sem fragmento DSC {needle!r}")

    # DTS/defconfig quando presentes (arvore real ou mutacao).
    if dts_text is not None:
        t = re.sub(r"/\*.*?\*/", "", dts_text, flags=re.S)
        m = re.search(r"dsi@1420a000\s*\{(.*?)\n\t\t\};", t, re.S)
        if not m:
            errs.append("DTS sem bloco dsi@1420a000")
        elif 'status = "disabled";' not in m.group(1):
            errs.append('DTS dsi@1420a000 sem status = "disabled"')
        if m and 'status = "okay"' in m.group(1):
            errs.append('DTS dsi@1420a000 com status = "okay"')
    for cfg, t in (cfg_texts or {}).items():
        if re.search(r"^CONFIG_DRM_MEDIATEK_DSI_MT6899=[ym]", t, re.M):
            errs.append(f"{cfg}: DSI_MT6899 ligado (=y/=m)")
        if "# CONFIG_DRM_MEDIATEK_DSI_MT6899 is not set" not in t:
            errs.append(f"{cfg}: sem pin explicito not-set do DSI")
    return errs


def main(argv):
    root = Path(".")
    if "--root" in argv:
        root = Path(argv[argv.index("--root") + 1])
    errs = check(root)
    if errs:
        print("FAIL check-rodin-dsi-mt6899-failclosed")
        for e in errs:
            print(" -", e)
        return 2 if any(e.startswith("ilegivel") for e in errs) else 1
    print("PASS check-rodin-dsi-mt6899-failclosed (disabled, HW=0)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
