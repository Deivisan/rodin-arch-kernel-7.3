#!/usr/bin/env python3
# Fail closed: MT6363 main PMIC fragment (mt6899-mt6363.dtsi) must
# stay status = "disabled" under the disabled &spmi, define exactly
# the 36 vendor rails verbatim (node/compatible/min/max), carry no
# regulator-always-on/boot-on, and reference no undefined supply
# label.  NAO-FLASHABLE, HW=0: rails must never be powered from
# this fragment; wiring APU/fingerprint/UFS supplies is a later
# lane with drivers measured and Deivison's explicit OK.
#
# Usage: check-rodin-mt6363-disabled.py [fragment.dtsi] [tree-root]
#   fragment defaults to the in-tree path relative to this script;
#   tree-root (optional) also checks &spmi/&mt6368 stay disabled in
#   mt6899.dtsi and that no *-supply = <&mt6363_*> in the DTS tree
#   dangles (every referenced label must be defined here).
import pathlib
import re
import sys

# label: (node, regulator-compatible, min-uV, max-uV); vendor
# mt6363.dtsi verbatim, *_sshub deleted by vendor mt6899.dts.
EXPECTED = {
    'mt6363_vs2': ('vs2', 'VS2', '300000', '1600000'),
    'mt6363_vbuck1': ('vbuck1', 'VBUCK1', '300000', '1193750'),
    'mt6363_vbuck2': ('vbuck2', 'VBUCK2', '300000', '1193750'),
    'mt6363_vbuck3': ('vbuck3', 'VBUCK3', '300000', '1193750'),
    'mt6363_vbuck4': ('vbuck4', 'VBUCK4', '300000', '1193750'),
    'mt6363_vbuck5': ('vbuck5', 'VBUCK5', '300000', '1193750'),
    'mt6363_vbuck6': ('vbuck6', 'VBUCK6', '300000', '1193750'),
    'mt6363_vbuck7': ('vbuck7', 'VBUCK7', '300000', '1193750'),
    'mt6363_vs1': ('vs1', 'VS1', '300000', '2200000'),
    'mt6363_vs3': ('vs3', 'VS3', '300000', '1193750'),
    'mt6363_vsram_digrf': ('vsram-digrf', 'VSRAM_DIGRF', '400000', '1193750'),
    'mt6363_vsram_mdfe': ('vsram-mdfe', 'VSRAM_MDFE', '400000', '1193750'),
    'mt6363_vsram_modem': ('vsram-modem', 'VSRAM_MODEM', '400000', '1193750'),
    'mt6363_vsram_cpub': ('vsram-cpub', 'VSRAM_CPUB', '400000', '1193750'),
    'mt6363_vsram_cpum': ('vsram-cpum', 'VSRAM_CPUM', '400000', '1193750'),
    'mt6363_vsram_cpul': ('vsram-cpul', 'VSRAM_CPUL', '400000', '1193750'),
    'mt6363_vsram_apu': ('vsram-apu', 'VSRAM_APU', '400000', '1193750'),
    'mt6363_vemc': ('vemc', 'VEMC', '1200000', '3500000'),
    'mt6363_vcn13': ('vcn13', 'VCN13', '900000', '1810000'),
    'mt6363_vtref18': ('vtref18', 'VTREF18', '1800000', '3300000'),
    'mt6363_vaux18': ('vaux18', 'VAUX18', '1800000', '3300000'),
    'mt6363_vcn15': ('vcn15', 'VCN15', '600000', '2100000'),
    'mt6363_vufs18': ('vufs18', 'VUFS18', '600000', '2100000'),
    'mt6363_vio18': ('vio18', 'VIO18', '600000', '2100000'),
    'mt6363_vm18': ('vm18', 'VM18', '550000', '1850000'),
    'mt6363_va15': ('va15', 'VA15', '600000', '2100000'),
    'mt6363_vrf18': ('vrf18', 'VRF18', '600000', '2100000'),
    'mt6363_vrfio18': ('vrfio18', 'VRFIO18', '600000', '2100000'),
    'mt6363_vio075': ('vio075', 'VIO075', '600000', '800000'),
    'mt6363_vufs12': ('vufs12', 'VUFS12', '550000', '1850000'),
    'mt6363_va12_1': ('va12-1', 'VA12_1', '600000', '2100000'),
    'mt6363_va12_2': ('va12-2', 'VA12_2', '600000', '2100000'),
    'mt6363_vrf12': ('vrf12', 'VRF12', '600000', '2100000'),
    'mt6363_vrf13': ('vrf13', 'VRF13', '900000', '1810000'),
    'mt6363_vrf09': ('vrf09', 'VRF09', '900000', '1810000'),
    'mt6363_isink_load': ('isink-load', 'isink_load', None, None),
}
CONSUMER_RAILS = {"mt6363_vsram_apu", "mt6363_vbuck2",
                  "mt6363_vufs18", "mt6363_vemc", "mt6363_vio18"}


def strip_comments(text):
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return re.sub(r"//[^\n]*", "", text)


def main():
    here = pathlib.Path(__file__).resolve()
    frag = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else (
        here.parent.parent / "arch/arm64/boot/dts/mediatek"
        / "mt6899-mt6363.dtsi")
    fails = []
    if not frag.is_file():
        print(f"FAIL: no such fragment: {frag}")
        return 1
    code = strip_comments(frag.read_text())

    if not re.search(r"&spmi\s*\{\s*mt6363:\s*main-pmic@4\s*\{", code):
        fails.append("mt6363: main-pmic@4 not directly under &spmi")
    for pat, what in [
            (r'compatible = "mediatek,mt6363";', "compatible"),
            (r"reg = <0x4 0>;", "reg <0x4 0> (SPMI slave 4)"),
            (r"interrupts = <4>;", "interrupts <4>")]:
        if not re.search(pat, code):
            fails.append(f"missing/wrong {what}")
    # Flexible spacing: status="okay" in a later &mt6363 override
    # merged over the disabled node and evaded the exact-space
    # regex.  Any status assignment counts; exactly one, disabled.
    statuses = re.findall(r'\bstatus\s*=\s*"([^"]+)"\s*;', code)
    if len(re.findall(r"\bstatus\s*=", code)) != 1:
        fails.append("status assignments != 1 (override/delete?)")
    for bad in ("/delete-property/", "/delete-node/"):
        if bad in code:
            fails.append(f"forbidden {bad} present (removes disabled)")
    if statuses != ["disabled"]:
        fails.append(f"status values {statuses}, want exactly "
                     '["disabled"] (checker exige disabled)')
    for bad in ("regulator-always-on", "regulator-boot-on",
                "wakeup-source", "_sshub"):
        if bad in code:
            fails.append(f"forbidden {bad} present")

    found = {}
    for m in re.finditer(r"(mt6363_\w+): ([\w-]+) \{([^}]*)\};", code):
        lbl, node, body = m.groups()
        if lbl in found:
            fails.append(f"duplicate rail label {lbl}")
        g = lambda p: (re.search(p, body).group(1)
                       if re.search(p, body) else None)
        found[lbl] = (node, g(r'regulator-compatible = "([^"]+)"'),
                      g(r"regulator-min-microvolt = <(\d+)>"),
                      g(r"regulator-max-microvolt = <(\d+)>"))
        if g(r'regulator-name = "([^"]+)"') != lbl:
            fails.append(f"{lbl}: regulator-name != label")
    if set(found) != set(EXPECTED):
        fails.append(f"rail set differs: missing="
                     f"{sorted(set(EXPECTED) - set(found))} extra="
                     f"{sorted(set(found) - set(EXPECTED))}")
    for lbl in sorted(set(found) & set(EXPECTED)):
        if found[lbl] != EXPECTED[lbl]:
            fails.append(f"{lbl}: {found[lbl]} != vendor "
                         f"{EXPECTED[lbl]}")
    for lbl in sorted(CONSUMER_RAILS - set(found)):
        fails.append(f"consumer rail {lbl} not defined")

    # Any &mt6363_* reference in code is wiring, whatever the
    # property/spacing/phandle position (vcc-supply=<&..> and
    # multi-phandle lists evaded the exact '-supply = <&..>' form).
    supplies = re.findall(r"&(mt6363_\w+)", code)
    for lbl in supplies:
        if lbl not in found:
            fails.append(f"dangling supply reference &{lbl}")
    if supplies:
        fails.append(f"fragment wires supplies {supplies}; wiring "
                     "is a separate lane, labels only here")

    if len(sys.argv) > 2:
        tree = pathlib.Path(sys.argv[2])
        dts = tree / "arch/arm64/boot/dts/mediatek"
        soc = dts / "mt6899.dtsi"
        if not soc.is_file():
            fails.append(f"tree mt6899.dtsi missing: {soc}")
        else:
            soc_code = strip_comments(soc.read_text())
            for lbl in ("spmi", "mt6368"):
                m = re.search(lbl + r": [\w@-]+ \{(.*?)\n\t\t\};",
                              soc_code, re.S)
                if not m or 'status = "disabled";' not in m.group(1):
                    fails.append(f"&{lbl} not disabled in mt6899.dtsi")
            if "mt6363:" in soc_code:
                fails.append("mt6363 also defined in mt6899.dtsi "
                             "(duplicate label when fragment lands)")
        for f in sorted(dts.glob("*.dts*")):
            if f.resolve() == frag.resolve():
                continue
            for lbl in re.findall(r"[\w-]+-supply = <&(mt6363_\w+)>",
                                  strip_comments(f.read_text())):
                if lbl not in found:
                    fails.append(f"{f.name}: dangling supply &{lbl}")

    print(f"rails={len(found)}/36 statuses={statuses} "
          f"supplies-wired={len(supplies)}")
    for f in fails:
        print(f"FAIL: {f}")
    if fails:
        return 1
    print("verify OK: mt6363 main-pmic@4 disabled, 36 vendor rails "
          "verbatim, no always-on/boot-on, no dangling supply")
    return 0


if __name__ == "__main__":
    sys.exit(main())
