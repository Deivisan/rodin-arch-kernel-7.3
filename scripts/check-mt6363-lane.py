#!/usr/bin/env python3
"""Lane 04 MT6363 checker: fail-closed invariants vs the real DTS.

PASS means: consolidado DTS fragment stays disabled with exactly
the 36 vendor rails, no always-on/boot-on, no supply wiring, and
the guard skeleton probes -ENODEV with zero actuation APIs.
Shape divergences vs the upstream mt6363-regulator binding/driver
(already in the real 7.3 tree, CONFIG_REGULATOR_MT6363=y) are
reported as GAP lines, not hidden and not PASS-washed.

Usage: check-mt6363-lane.py [fragment.dtsi] [guard.c] [binding.yaml]
Defaults: consolidado fragment + this lane's staging files.
NAO-FLASHABLE, HW=0.
"""
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent.parent
DEFAULT_DTS = (HERE / "arch/arm64/boot/dts/mediatek/"
               "mt6899-mt6363.dtsi")
# Upstream of_match rail names (mt6363-regulator.c, 35 rails).
UPSTREAM_RAILS = {
    "vbuck1", "vbuck2", "vbuck3", "vbuck4", "vbuck5", "vbuck6",
    "vbuck7", "vs1", "vs2", "vs3", "va12-1", "va12-2", "va15",
    "vaux18", "vcn13", "vcn15", "vemc", "vio0p75", "vio18",
    "vm18", "vsram-apu", "vsram-cpub", "vsram-cpum", "vsram-cpul",
    "vsram-digrf", "vsram-mdfe", "vsram-modem", "vrf0p9", "vrf12",
    "vrf13", "vrf18", "vrf-io18", "vtref18", "vufs12", "vufs18",
}
# Vendor node -> upstream node renames; isink-load has no upstream.
RENAMES = {"vio075": "vio0p75", "vrf09": "vrf0p9",
           "vrfio18": "vrf-io18"}
FORBIDDEN_GUARD = (
    "regmap_read", "regmap_write", "regmap_update_bits",
    "spmi_ext_register_read", "spmi_ext_register_write",
    "regulator_register", "devm_regulator_register",
    "regulator_enable", "regulator_set_voltage",
    "always-on", "boot-on", "of_platform_populate",
    "mfd_add_devices", "devm_mfd_add_devices",
)


def strip_comments(text):
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return re.sub(r"//[^\n]*", "", text)


def check(dts_path, guard_path, binding_path):
    fails, gaps = [], []
    for p, what in ((dts_path, "DTS"), (guard_path, "guard"),
                    (binding_path, "binding")):
        if not p.is_file() or p.stat().st_size == 0:
            fails.append(f"{what} missing/empty: {p}")
    if fails:
        return fails, gaps
    dts = strip_comments(dts_path.read_text())
    guard = strip_comments(guard_path.read_text())
    binding = binding_path.read_text()

    # --- DTS fail-closed invariants (real consolidado fragment) ---
    if not re.search(r"&spmi\s*\{\s*mt6363:\s*main-pmic@4\s*\{", dts):
        fails.append("mt6363: main-pmic@4 not directly under &spmi")
    if 'compatible = "mediatek,mt6363";' not in dts:
        fails.append('missing compatible = "mediatek,mt6363"')
    if "reg = <0x4 0>;" not in dts:
        fails.append("reg != <0x4 0> (SPMI slave 4, SPMI_USID 0)")
    statuses = re.findall(r'status = "([^"]+)";', dts)
    # main-pmic@4 + regulators{}: ambos disabled (DTS atual).
    if statuses != ["disabled"] * 3:  # pmic+regulators+adc
        fails.append(f"status values {statuses}, "
                     "want 3x disabled")
    for bad in ("regulator-always-on", "regulator-boot-on",
                "wakeup-source", "_sshub"):
        if bad in dts:
            fails.append(f"forbidden {bad} in DTS")
    if re.search(r"[\w-]+-supply = <&mt6363_\w+>", dts):
        fails.append("fragment wires a mt6363 supply (later lane)")
    # Vendor interrupts=<4> corrigido p/ 3-cell SPMI <4 0 4>
    # (USID, peripheral, LEVEL_HIGH); forma vendor reprova.
    if re.search(r"interrupts = <\d+>;", dts) or \
            dts.count("interrupts =") != 1:
        fails.append("interrupts vendor 1-cell/duplicado presente")
    if "interrupts = <4 0 4>;" not in dts:
        fails.append("interrupts != <4 0 4> "
                     "(USID, peripheral, LEVEL_HIGH)")

    rails = re.findall(r"(mt6363_\w+): ([\w-]+) \{", dts)
    labels = [lbl for lbl, _ in rails]
    nodes = [node for _, node in rails]
    if len(rails) != 36 or len(set(labels)) != 36:
        fails.append(f"rails={len(rails)} unique={len(set(labels))},"
                     " want 36/36 vendor rails")
    expected = {
        "mt6363_isink_load", "mt6363_va12_1", "mt6363_va12_2",
        "mt6363_va15", "mt6363_vaux18", "mt6363_vbuck1",
        "mt6363_vbuck2", "mt6363_vbuck3", "mt6363_vbuck4",
        "mt6363_vbuck5", "mt6363_vbuck6", "mt6363_vbuck7",
        "mt6363_vcn13", "mt6363_vcn15", "mt6363_vemc",
        "mt6363_vio075", "mt6363_vio18", "mt6363_vm18",
        "mt6363_vrf09", "mt6363_vrf12", "mt6363_vrf13",
        "mt6363_vrf18", "mt6363_vrfio18", "mt6363_vs1",
        "mt6363_vs2", "mt6363_vs3", "mt6363_vsram_apu",
        "mt6363_vsram_cpub", "mt6363_vsram_cpul",
        "mt6363_vsram_cpum", "mt6363_vsram_digrf",
        "mt6363_vsram_mdfe", "mt6363_vsram_modem",
        "mt6363_vtref18", "mt6363_vufs12", "mt6363_vufs18",
    }
    if set(labels) != expected:
        fails.append(f"label set differs: missing="
                     f"{sorted(expected - set(labels))} extra="
                     f"{sorted(set(labels) - expected)}")

    # --- Divergences vs upstream binding/driver (GAP, not FAIL) ---
    mapped = {RENAMES.get(n, n) for n in nodes}
    if mapped - UPSTREAM_RAILS != {"isink-load"}:
        gaps.append(f"unmapped vendor nodes: "
                    f"{sorted(mapped - UPSTREAM_RAILS)}")
    if UPSTREAM_RAILS - mapped:
        gaps.append(f"upstream rails absent in DTS: "
                    f"{sorted(UPSTREAM_RAILS - mapped)}")
    for old, new in RENAMES.items():
        if old in nodes:
            gaps.append(f"node {old} must rename to {new} "
                        "(upstream of_match)")
    gaps.append("isink-load: no upstream descriptor (35 vs 36)")
    if 'compatible = "mediatek,mt6363-regulator"' not in dts:
        gaps.append("regulators{} lacks upstream compatible "
                    "mediatek,mt6363-regulator + required reg base; "
                    "upstream probe would fail reading reg")
    if "regulator-compatible" in dts:
        gaps.append("regulator-compatible is vendor shape; upstream "
                    "matches rail node names directly")

    # --- Guard skeleton: -ENODEV, zero actuation ---
    if "return -ENODEV;" not in guard:
        fails.append("guard probe does not return -ENODEV")
    if '"mediatek,mt6363"' not in guard:
        fails.append("guard does not match mediatek,mt6363")
    if "module_spmi_driver" not in guard:
        fails.append("guard is not an spmi_driver")
    for bad in FORBIDDEN_GUARD:
        if bad in guard:
            fails.append(f"guard contains actuation API: {bad}")
    if re.search(r"return 0;\s*\}\s*\n\s*static const struct "
                 r"of_device_id", guard):
        fails.append("guard probe returns 0 (would claim PMIC)")

    # --- Binding draft sanity ---
    for needle in ("const: mediatek,mt6363\n",
                   "mediatek,mt6363-regulator",
                   'status = "disabled"'):
        if needle not in binding:
            fails.append(f"binding missing: {needle.strip()}")
    if "regulator-always-on" in binding.split("examples:")[-1]:
        fails.append("binding example uses regulator-always-on")
    return fails, gaps


def main(argv):
    dts = pathlib.Path(argv[1]) if len(argv) > 1 else DEFAULT_DTS
    guard = (pathlib.Path(argv[2]) if len(argv) > 2 else
             HERE / "lab/metodologia-73/04-mt6363/drivers/mfd/mt6363-rodin-guard.c")
    binding = (pathlib.Path(argv[3]) if len(argv) > 3 else
               HERE / "lab/metodologia-73/04-mt6363/Documentation/"
               "devicetree/bindings/mfd/mediatek,mt6363.yaml")
    fails, gaps = check(dts, guard, binding)
    for g in gaps:
        print(f"GAP: {g}")
    for f in fails:
        print(f"FAIL: {f}")
    if fails:
        return 1
    print("PASS: mt6363 main-pmic@4 disabled, 36 vendor rails, "
          "no always-on/boot-on/supply, guard probe -ENODEV "
          "zero actuation (NAO-FLASHABLE HW=0)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
