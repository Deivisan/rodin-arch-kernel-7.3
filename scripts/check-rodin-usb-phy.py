#!/usr/bin/env python3
"""Checker lane25: xsphy/tphy MT6899 fail-closed. NAO-FLASHABLE HW=0.

Falha se: MMIO/ioremap/regmap_write/clock/regulator/reset enable
alcancavel, tuning sem fonte, power_on/init/power_off sucesso
fake (return 0/(0)/0;), probe sem gate de provider do binding
(clocks/clock-names/power-domains) ou sem disabled->-ENODEV,
Kconfig default y/m ou Makefile fora do simbolo exato/objeto
itemizado phy-mtk-xsphy-mt6899.o. Wiring compile-only
(reposicao-1612): fragmento Kconfig/Makefile injetado no
overlay, fonte copiada + objeto explicito + anti-.ko no
mini-build e pin not-set em defconfig/seed/fragmento USB --
sem isso o driver era orfao do build e so o texto era gateado.
Uso: check-rodin-usb-phy.py [--root DIR] [--src C]
Exit 0 PASS, 1 FAIL.
"""
import argparse
import re
import sys
from pathlib import Path

FORBIDDEN = [
    "writel", "writew", "writeb", "readl", "ioremap", "regmap_write",
    "regmap_update_bits", "clk_prepare_enable", "clk_enable",
    "regulator_enable", "reset_control_deassert", "phy_create",
    "devm_phy_create", "of_phy_provider_register", "tuning",
]
# 'tuning' so em comentario explicativo; removido com comentarios.


def strip_comments(text):
    text = re.sub(r"/\*.*?\*/", " ", text, flags=re.S)
    return re.sub(r"//[^\n]*", " ", text)


def returns_of(code):
    return [re.sub(r"\s+", "", e)
            for e in re.findall(r"\breturn\b([^;]*);", code)]


def body_of(code, fn):
    m = re.search(rf"\b{fn}\s*\([^)]*\)\s*\{{(.*?)\n\}}", code, re.S)
    return m.group(1) if m else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(Path(__file__).resolve().parent.parent))
    ap.add_argument("--src", default=None)
    ap.add_argument("--stdin", action="store_true",
                    help="le fonte C do stdin (mutantes sem temp)")
    a = ap.parse_args()
    root = Path(a.root)
    src = Path(a.src) if a.src else root / "drivers/phy/mediatek/phy-mtk-xsphy-mt6899.c"
    errs = []
    if a.stdin:
        raw = sys.stdin.read()
    elif not src.is_file():
        print(f"FAIL: sem fonte {src}")
        return 1
    else:
        raw = src.read_text()
    code = strip_comments(raw)
    for tok in ("NAO-FLASHABLE", "HW=0", "mediatek,xsphy",
                "mt6899_xsphy_probe_decide", "of_device_is_available",
                '"clocks"', '"clock-names"', '"power-domains"',
                '"vusb33-supply"',
                "module_platform_driver(mt6899_xsphy_driver)"):
        if tok not in raw:
            errs.append(f"sem {tok!r}")
    for tok in FORBIDDEN:
        # Substring, nao \b: underscore e \w, entao \bioremap\b
        # deixava devm_ioremap_resource/writel_relaxed passar.
        if tok in code:
            errs.append(f"proibido {tok!r} (MMIO/tuning sem fonte/gate fechado)")
    # Sequencia exata (lane28): conjunto permitido deixava
    # "ret = 0; return ret;" passar (ret na allowlist) e
    # trocar um -ENODEV por -EPROBE_DEFER sem reprovar.
    rets = returns_of(code)
    want = ["-ENODEV", "-EPROBE_DEFER", "-ENODEV",
            "-ENODEV", "-ENODEV", "-ENODEV", "ret"]
    if rets != want:
        errs.append(f"returns fora do fail-closed: {rets} "
                    f"!= sequencia exata {want}")
    if len(re.findall(r"\bret\b", code)) != 5:
        errs.append("ret fora da forma exata (decl + decide + "
                    "log + return; ret=0 bindaria)")
    for fn in ("mt6899_xsphy_init", "mt6899_xsphy_power_on",
               "mt6899_xsphy_power_off"):
        body = body_of(code, fn)
        if body is None or returns_of(body) != ["-ENODEV"]:
            errs.append(f"{fn} nao e erro explicito -ENODEV: {body!r}")
    decide = body_of(code, "mt6899_xsphy_probe_decide")
    if decide is None or "-EPROBE_DEFER" not in decide:
        errs.append("decide sem -EPROBE_DEFER p/ provider faltante")
    # Gate antes de qualquer MMIO: MMIO ja proibido acima; ordem
    # textual decide < probe garante validacao primeiro.
    if code.find("mt6899_xsphy_probe_decide") > code.find("mt6899_xsphy_probe("):
        errs.append("decide depois do probe")
    # Fallback mediatek,xsphy e do upstream PHY_MTK_XSPHY=y;
    # esqueleto so reivindica o especifico (sem disputa).
    if '"mediatek,xsphy"' in code:
        errs.append("fallback mediatek,xsphy no esqueleto "
                    "(disputa com upstream)")
    if code.count('"mediatek,mt6899-xsphy"') != 1:
        errs.append("compatible especifico xsphy != x1")
    kc = root / "drivers/phy/mediatek/Kconfig.mt6899-xsphy"
    mk = root / "drivers/phy/mediatek/Makefile.mt6899-xsphy"
    if kc.is_file():
        k = kc.read_text()
        if "config PHY_MTK_XSPHY_MT6899" not in k:
            errs.append("Kconfig sem simbolo exato")
        if "depends on OF && !PHY_MTK_XSPHY" not in k:
            errs.append("Kconfig sem exclusao do upstream xsphy")
        if re.search(r"^\s*default\s+[ym]\b", k, re.M):
            errs.append("Kconfig default y/m (flip)")
    else:
        errs.append("sem Kconfig.mt6899-xsphy")
    if mk.is_file():
        lines = [l.strip() for l in mk.read_text().splitlines()
                 if l.strip() and not l.strip().startswith("#")]
        if lines != ["obj-$(CONFIG_PHY_MTK_XSPHY_MT6899) += phy-mtk-xsphy-mt6899.o"]:
            errs.append(f"Makefile fora allowlist objeto itemizado: {lines}")
    else:
        errs.append("sem Makefile.mt6899-xsphy")
    # Wiring compile-only: orfao do overlay = .c nunca compila.
    wiring = {
        "scripts/ci/inject_mt6899_overlay.py": [
            '"drivers/phy/mediatek/Kconfig.mt6899-xsphy"',
            '"drivers/phy/mediatek/Makefile.mt6899-xsphy"',
            '"PHY_MTK_XSPHY_MT6899"'],
        "scripts/ci/mini-build.sh": [
            "drivers/phy/mediatek/phy-mtk-xsphy-mt6899.c",
            "drivers/phy/mediatek/phy-mtk-xsphy-mt6899.o",
            "phy-mtk-xsphy-mt6899.ko"],
        "arch/arm64/configs/rodin_defconfig": [
            "# CONFIG_PHY_MTK_XSPHY_MT6899 is not set"],
        "arch/arm64/configs/seed-off.config": [
            "# CONFIG_PHY_MTK_XSPHY_MT6899 is not set"],
        "arch/arm64/configs/rodin-73-usb.config": [
            "# CONFIG_PHY_MTK_XSPHY_MT6899 is not set"],
    }
    for rel, toks in wiring.items():
        f = root / rel
        if not f.is_file():
            errs.append(f"wiring: sem {rel}")
            continue
        body = f.read_text()
        for tok in toks:
            if body.count(tok) != 1:
                errs.append(f"wiring: {rel} {tok!r} x{body.count(tok)}"
                            " != 1 (xsphy orfao/flip)")
        if rel.endswith(".config") or rel.endswith("defconfig"):
            if re.search(r"^CONFIG_PHY_MTK_XSPHY_MT6899=[ym]$",
                         body, re.M):
                errs.append(f"wiring: {rel} xsphy MT6899 ligado")
    if errs:
        print("FAIL lane25 xsphy:")
        for e in errs:
            print(" -", e)
        return 1
    print("PASS lane25 xsphy fail-closed (sem MMIO/tuning, power_on=-ENODEV)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
