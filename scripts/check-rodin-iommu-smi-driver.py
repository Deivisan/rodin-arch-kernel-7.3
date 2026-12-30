#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Fail-closed gate: MT6899 IOMMU/SMI skeleton driver/build.

NAO-FLASHABLE, HW=0.  The 42 DTS nodes stay disabled and
MTK_IOMMU/MTK_SMI/IOMMU_SUPPORT stay off (census in
check-rodin-iommu-smi-disabled.py / -estrangeiro.py); this
gate proves the new skeleton cannot quietly become a real
driver: probe validates the exact DT shape including
single-cell #iommu-cells/#mediatek,larb-cells declarations
(a two-cell declaration must not pass on its first cell)
and refuses any consumer already referencing this provider
(iommus/mediatek,larb(s)/mediatek,smi-supply, unparseable
lists included), delegates to the pure header gate with an
all-zero claim record (gate refuses -ENODEV, exact {0,1}
domain, never succeeds) and stays the only .probe, no
MMIO/clock/regulator/IRQ/iommu registration token exists in
the source, the census macros cannot be #undef/redefined in
source or header, the errno macros the gate negates are
pinned to their nonzero values (ENODEV=0 would turn the
all-zero refusal into probe success) and cannot be rebound
either, and no return-0 spelling (return (0);, return -0;)
exists in source or header, the Kconfig symbol
selects/implies nothing
and has no default/def_*, the Makefile fragment has exactly
one build line (no obj-y side door), the off-pin is
mirrored in defconfig/seed-off/fragment, and the mini-build
wiring (latent census, overlay copy, explicit compile-only
.o, System.map/.ko absence, this checker) plus the overlay
injector wiring are each present exactly once.  Removing
any wire, flipping the symbol or adding a hardware token
fails, never skips.  Usage: $0 [--root <repo-root>]
"""
import argparse
import re
import sys
from pathlib import Path

SYM = "MTK_MT6899_IOMMU_SMI"
SRC = "drivers/iommu/mtk-iommu-smi-mt6899.c"
HDR = "drivers/iommu/mtk-iommu-smi-mt6899.h"
KCFG = "drivers/iommu/Kconfig.mt6899-iommu-smi"
MKFRAG = "drivers/iommu/Makefile.mt6899-iommu-smi"
CONFIGS = ("arch/arm64/configs/rodin_defconfig",
           "arch/arm64/configs/seed-off.config",
           "arch/arm64/configs/rodin-73-iommu-ext.config")
COMPATS = ("mediatek,mt6899-smi-common",
           "mediatek,mt6991-smi-common",
           "mediatek,mt6899-smi-larb",
           "mediatek,mt6899-disp-iommu",
           "mediatek,mt6899-mdp-iommu",
           "mediatek,mt6899-apu-iommu0",
           "mediatek,mt6899-apu-iommu1")
FORBIDDEN = ("iommu_device_register", "iommu_domain_alloc",
             "devm_ioremap", "ioremap(", "readl", "writel",
             "clk_get", "clk_prepare", "regulator_get",
             "request_irq", "of_iommu", "mtk_smi_larb_enable",
             "dma_map", "iova_")
RETURN_ZERO = re.compile(r"return\s*\(?\s*-?\s*0\s*\)?\s*;")
MINI_WIRES = (
    '"MTK_MT6899_IOMMU_SMI|drivers/iommu/Kconfig.mt6899-iommu-smi'
    '|drivers/iommu/Makefile.mt6899-iommu-smi'
    '|drivers/iommu/mtk-iommu-smi-mt6899.c'
    ',drivers/iommu/mtk-iommu-smi-mt6899.h"',
    'python3 "$ROOT/scripts/check-rodin-iommu-smi-driver.py" '
    '--root "$ROOT"',
    "drivers/iommu/mtk-iommu-smi-mt6899.c \\",
    "drivers/iommu/mtk-iommu-smi-mt6899.h; do",
    "\tdrivers/iommu/mtk-iommu-smi-mt6899.o\n",
    'grep -q " mtk_iommu_smi_mt6899_probe\\$" "$OUT/System.map"',
    'find "$OUT" -name "mtk-iommu-smi-mt6899.ko"',
)
INJECT_WIRES = (
    'inject_kconfig(root, tree,\n'
    '                   "drivers/iommu/Kconfig.mt6899-iommu-smi",\n'
    '                   "drivers/iommu/Kconfig",\n'
    '                   "MTK_MT6899_IOMMU_SMI", terminator=None)',
    'inject_makefile(root, tree,\n'
    '                    "drivers/iommu/Makefile.mt6899-iommu-smi",\n'
    '                    "drivers/iommu/Makefile")',
)
FILES = (SRC, HDR, KCFG, MKFRAG, "scripts/ci/mini-build.sh",
         "scripts/ci/inject_mt6899_overlay.py",
         "scripts/check-rodin-iommu-estrangeiro.py") + CONFIGS


def check(files):
    """files: {relpath: text}. Returns list of failure strings."""
    fails = []
    for rel in FILES:
        if not files.get(rel):
            fails.append(f"missing/empty: {rel}")
    if fails:
        return fails
    src, kcfg, mk = files[SRC], files[KCFG], files[MKFRAG]
    if src.count("return mtk_iommu_smi_mt6899_probe_gate(&deps);") != 1:
        fails.append("probe must delegate to the pure gate exactly once")
    if "return -ENODEV;" in src:
        fails.append("probe bypasses the pure gate (return -ENODEV;)")
    if src.count("struct mtk_iommu_smi_mt6899_deps deps = { 0 };") != 1:
        fails.append("probe claims must start all-zero exactly once")
    # DT-shape validation must stay wired before the gate: a
    # fallback compatible / second reg / unproven provider
    # property / drifted id otherwise passes as "validated".
    for needle in ("mtk_iommu_smi_mt6899_dt_shape_ok(pdev)",
                   "of_property_count_strings",
                   '"mediatek,common-id"', '"mediatek,larb-id"',
                   '"#mediatek,larb-cells"', '"#iommu-cells"',
                   "for_each_property_of_node",
                   "mtk_iommu_smi_mt6899_no_consumer(np)",
                   "for_each_of_allnodes",
                   "of_find_node_by_phandle",
                   '"iommus"', '"mediatek,larb"',
                   '"mediatek,larbs"', '"mediatek,smi-supply"',
                   'of_property_count_u32_elems(np, '
                   '"#iommu-cells") != 1',
                   '"#mediatek,larb-cells") != 1',
                   "return -EINVAL;"):
        if needle not in src:
            fails.append(f"DT shape guard missing: {needle}")
    for needle, want in (('"mediatek,common-id"', 3),
                         ('"mediatek,larb-id"', 3),
                         ('"#mediatek,larb-cells"', 5),
                         ('"#iommu-cells"', 4),
                         ('"iommus"', 1),
                         ('"mediatek,larb"', 1),
                         ('"mediatek,larbs"', 1),
                         ('"mediatek,smi-supply"', 1),
                         ("for_each_of_allnodes", 1),
                         ("mtk_iommu_smi_mt6899_no_consumer(np)",
                          1),
                         ("device_get_match_data", 1)):
        if src.count(needle) != want:
            fails.append(f"DT shape guard count {needle} "
                         f"{src.count(needle)} != {want}")
    if src.count("mtk_iommu_smi_mt6899_dt_shape_ok(pdev)") != 1:
        fails.append("DT shape guard must be called exactly once")
    elif src.index("mtk_iommu_smi_mt6899_dt_shape_ok(pdev)") > \
            src.index("return mtk_iommu_smi_mt6899_probe_gate(&deps);"):
        fails.append("DT shape guard must run before the gate")
    if src.count(".probe = mtk_iommu_smi_mt6899_probe,") != 1:
        fails.append(".probe must stay the refusing probe exactly once")
    if src.count("module_platform_driver("
                 "mtk_iommu_smi_mt6899_driver);") != 1:
        fails.append("module_platform_driver wiring drift")
    for tok in FORBIDDEN:
        if tok in src:
            fails.append(f"forbidden hardware token in source: {tok}")
    got = re.findall(r'\.compatible = "([^"]+)"', src)
    if got != list(COMPATS):
        fails.append(f"compatible census drift: {got}")
    hdr = files[HDR]
    for macro, val in (("MT6899_IOMMU_SMI_NODE_COUNT", 42),
                       ("MT6899_IOMMU_SMI_COMPAT_COUNT",
                        len(COMPATS))):
        if hdr.count(f"#define {macro}\t{val}\n") != 1:
            fails.append(f"header census drift: {macro} != {val}")
        # Any-spacing second define or an #undef in header or
        # source would silently rebind the static_assert census.
        if len(re.findall(rf"^\s*#\s*define\s+{macro}\b",
                          hdr, re.M)) != 1:
            fails.append(f"header census redefined: {macro}")
        for rel, text in ((SRC, src), (HDR, hdr)):
            if re.search(rf"^\s*#\s*(undef|define)\s+{macro}\b",
                         text, re.M) and rel == SRC:
                fails.append(f"census macro rebound in source: {macro}")
            if re.search(rf"^\s*#\s*undef\s+{macro}\b",
                         text, re.M):
                fails.append(f"census macro #undef in {rel}: {macro}")
    for needle in ("mtk_iommu_smi_mt6899_probe_gate(",
                   "deps->node_available & ~1",
                   "return -MT6899_IOMMU_SMI_ENODEV;",
                   "return -MT6899_IOMMU_SMI_EINVAL;",
                   "return -MT6899_IOMMU_SMI_EPROBE_DEFER;",
                   "return -MT6899_IOMMU_SMI_EOPNOTSUPP;"):
        if needle not in hdr:
            fails.append(f"header gate missing: {needle}")
    # The errno macros are the refusal itself: pinning only the
    # census left ENODEV=0 turning -ENODEV into probe success
    # with every needle intact (lote 0453 mutant, rc=0).
    for macro, val in (("MT6899_IOMMU_SMI_ENODEV", 19),
                       ("MT6899_IOMMU_SMI_EINVAL", 22),
                       ("MT6899_IOMMU_SMI_EOPNOTSUPP", 95),
                       ("MT6899_IOMMU_SMI_EPROBE_DEFER", 517)):
        if len(re.findall(rf"^#define {macro}\s+{val}$",
                          hdr, re.M)) != 1 or \
                len(re.findall(rf"^\s*#\s*define\s+{macro}\b",
                               hdr, re.M)) != 1:
            fails.append(f"header errno drift: {macro} != {val}")
        for rel, text in ((SRC, src), (HDR, hdr)):
            if re.search(rf"^\s*#\s*undef\s+{macro}\b",
                         text, re.M):
                fails.append(f"errno macro #undef in {rel}: {macro}")
            if rel == SRC and re.search(
                    rf"^\s*#\s*define\s+{macro}\b", text, re.M):
                fails.append(f"errno macro rebound in source: {macro}")
    # Any return-0 spelling, not just "return 0;": an early
    # "return (0);" in probe passed with the gate intact.
    for rel, text in ((SRC, src), (HDR, hdr)):
        if RETURN_ZERO.search(text):
            fails.append(f"success return spelling in {rel} "
                         f"(gate must never succeed)")
    if src.count("static_assert(sizeof(mtk_iommu_smi_mt6899_"
                 "of_match)") != 1:
        fails.append("compile-time census static_assert missing")
    if "MT6899_IOMMU_SMI_COMPAT_COUNT," not in src:
        fails.append("static_assert not tied to header census")
    if kcfg.count(f"config {SYM}\n") != 1:
        fails.append("Kconfig symbol must be defined exactly once")
    if re.search(r"^\s*(default|select|imply|def_bool|"
                 r"def_tristate)\s", kcfg, re.M):
        fails.append("Kconfig must have no default/select/imply/def_*")
    if kcfg.count("\tdepends on OF\n") != 1 or \
            len(re.findall(r"^\s*depends on\s", kcfg, re.M)) != 1:
        fails.append("Kconfig must depend only on OF")
    if mk.count(f"obj-$(CONFIG_{SYM}) += "
                "mtk-iommu-smi-mt6899.o") != 1:
        fails.append("Makefile fragment obj- line drift")
    # Exactly one build line: an extra obj-y/obj-m/ccflags line
    # would link the object around the OFF pin unnoticed.
    build = [ln for ln in mk.splitlines()
             if ln.strip() and not ln.lstrip().startswith("#")]
    if build != [f"obj-$(CONFIG_{SYM}) += "
                 "mtk-iommu-smi-mt6899.o"]:
        fails.append(f"Makefile fragment extra build line: {build}")
    for rel in CONFIGS:
        lines = files[rel].splitlines()
        if lines.count(f"# CONFIG_{SYM} is not set") != 1:
            fails.append(f"{rel}: off-pin for {SYM} != 1x")
        if any(re.match(rf"CONFIG_{SYM}=[ym]$", ln) for ln in lines):
            fails.append(f"{rel}: {SYM} flipped on (sem flip)")
    if f'"{SYM}"' not in files["scripts/check-rodin-iommu-"
                               "estrangeiro.py"]:
        fails.append("symbol absent from estrangeiro census PINS")
    mini = files["scripts/ci/mini-build.sh"]
    for wire in MINI_WIRES:
        if mini.count(wire) != 1:
            fails.append(f"mini-build wire != 1x: {wire[:60]}")
    if ("latent_esperado_c=27" not in mini
            or "latent_esperado_all=52" not in mini
            or "checkpatch_esperado=76" not in mini
            or "24 nomeados + 52 latentes" not in mini):
        fails.append("mini-build latent census != 27 .c/52 .c+.h "
                     "(checkpatch 76=24+52)")
    inject = files["scripts/ci/inject_mt6899_overlay.py"]
    for wire in INJECT_WIRES:
        if inject.count(wire) != 1:
            fails.append(f"inject wire != 1x: {wire[:60]}")
    return fails


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    root = Path(ap.parse_args().root)
    files = {}
    for rel in FILES:
        p = root / rel
        files[rel] = p.read_text() if p.is_file() else ""
    fails = check(files)
    if fails:
        print("\n".join("FAIL " + f for f in fails), file=sys.stderr)
        return 1
    print("iommu-smi driver OK: skeleton -ENODEV, simbolo OFF x3, "
          "objeto compile-only wirado, zero registro iommu")
    return 0


if __name__ == "__main__":
    sys.exit(main())
