#!/usr/bin/env python3
"""Lane 42 checker: mmsys CCF contract vs series 0119-0121.

Fail-closed, source-real: parses the consolidado patches
0119/0120/0121 for provider compatibles/regs and consumer
clock ids, then asserts header/binding/driver match
exactly, driver defers, registers no provider, does no
register writes, invents no gate/NR_CLK, nodes disabled.
check_texts() is pure so negative tests mutate in memory.
"""
import argparse
import pathlib
import re
import sys

PROVIDERS = {  # label: (compatible, reg, header prefix)
    "dispsys_config_clk": ("mediatek,mt6899-mmsys0", "0x14000000", "CLK_MMSYS0"),
    "dispsys1_config_clk": ("mediatek,mt6899-mmsys1", "0x14200000", "CLK_MMSYS1"),
    "ovlsys_config_clk": ("mediatek,mt6899-ovlsys_config", "0x14400000", "CLK_OVLSYS"),
}
EXPECTED_IDS = {  # consumer ids in 0120/0121: label -> sorted
    "dispsys_config_clk": [3],
    "dispsys1_config_clk": [3, 21, 29, 53],
    "ovlsys_config_clk": [7, 9],
}


def check_texts(hdr, drv, bind, mk, p119, p120, p121):
    """Return (0, pass-msg) or (1, fail-msg)."""
    for label, (compat, reg, _pfx) in PROVIDERS.items():
        if f"{label}: syscon@{reg[2:]}" not in p119:
            return 1, f"0119 sem {label}@{reg}"
        if f'compatible = "{compat}", "syscon"' not in p119:
            return 1, f"0119 compatible divergente {compat}"
    if p119.count('status = "disabled"') < 4:
        return 1, "0119 nos display nao estao todos disabled"
    added = "\n".join(ln for ln in p119.splitlines()
                      if ln.startswith("+"))
    if 'status = "okay"' in added:
        return 1, "0119 flip detectado"
    if p119.count("mediatek,mm-hw-ccf") != 1:
        return 1, "0119 mm-hw-ccf nao e so do mmsys1"

    got = {k: set() for k in PROVIDERS}
    for text in (p120, p121):
        for label, cid in re.findall(
                r"<&(dispsys_config_clk|dispsys1_config_clk|"
                r"ovlsys_config_clk) (\d+)>", text):
            got[label].add(int(cid))
    for label, ids in EXPECTED_IDS.items():
        if sorted(got[label]) != ids:
            return 1, f"ids {label}: fonte={sorted(got[label])} esperado={ids}"

    defines = dict(re.findall(r"#define\s+(CLK_\w+)\s+(\d+)", hdr))
    for label, ids in EXPECTED_IDS.items():
        pfx = PROVIDERS[label][2]
        hdr_ids = sorted(int(v) for k, v in defines.items()
                         if k.startswith(pfx + "_"))
        if hdr_ids != ids:
            return 1, f"header {pfx}: {hdr_ids} != fonte {ids}"
    if any(k.endswith("_NR_CLK") for k in defines):
        return 1, "header inventa NR_CLK sem tabela vendor"

    for _label, (compat, _reg, _pfx) in PROVIDERS.items():
        if f'.compatible = "{compat}"' not in drv:
            return 1, f"driver sem of_match {compat}"
    if "-EPROBE_DEFER" not in drv:
        return 1, "driver nao e fail-closed (sem EPROBE_DEFER)"
    for banned in ("of_clk_add", "writel", "regmap_write", "GATE(",
                   "mtk_clk_register", "clk_register"):
        if banned in drv:
            return 1, f"driver contem {banned}: provider/escrita inventada"
    for macro in defines:
        if macro not in drv:
            return 1, f"driver nao referencia {macro}"

    for _label, (compat, _reg, _pfx) in PROVIDERS.items():
        if compat not in bind:
            return 1, f"binding sem {compat}"
    for needle in ('"#clock-cells"', "mediatek,mm-hw-ccf",
                   "additionalProperties: false", 'status = "disabled"'):
        if needle not in bind:
            return 1, f"binding sem {needle}"
    if 'status = "okay"' in bind:
        return 1, "binding exemplo com flip"
    if "clk-mt6899-mmsys.o" not in mk:
        return 1, "Makefile fragment sem clk-mt6899-mmsys.o"

    return 0, ("mmsys-ccf: providers 3, ids "
               + ",".join(f"{k}={v}" for k, v in EXPECTED_IDS.items())
               + ", fail-closed, sem provider/escrita/NR inventado")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--patches", required=True,
                    help="dir with 0119/0120/0121 patches")
    a = ap.parse_args()
    root, patches = pathlib.Path(a.root), pathlib.Path(a.patches)
    rc, msg = check_texts(
        (root / "include/dt-bindings/clock/mt6899-mmsys-clk.h").read_text(),
        (root / "drivers/clk/mediatek/clk-mt6899-mmsys.c").read_text(),
        (root / "Documentation/devicetree/bindings/clock/"
         "mediatek,mt6899-mmsys-clock.yaml").read_text(),
        (root / "drivers/clk/mediatek/Makefile.mt6899").read_text(),
        next(patches.glob("0119*.patch")).read_text(),
        next(patches.glob("0120*.patch")).read_text(),
        next(patches.glob("0121*.patch")).read_text())
    print(("PASS " if rc == 0 else "FAIL: ") + msg)
    return rc


if __name__ == "__main__":
    sys.exit(main())
