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
# mt6363.dtsi verbatim, *_sshub deleted by vendor mt6899.dts;
# node vio0p75/vrf0p9/vrf-io18 = nodename canonico upstream
# (vendor vio075/vrf09/vrfio18, noite-0512/09), labels intactos.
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
    'mt6363_vrfio18': ('vrf-io18', 'VRFIO18', '600000', '2100000'),
    'mt6363_vio075': ('vio0p75', 'VIO075', '600000', '800000'),
    'mt6363_vufs12': ('vufs12', 'VUFS12', '550000', '1850000'),
    'mt6363_va12_1': ('va12-1', 'VA12_1', '600000', '2100000'),
    'mt6363_va12_2': ('va12-2', 'VA12_2', '600000', '2100000'),
    'mt6363_vrf12': ('vrf12', 'VRF12', '600000', '2100000'),
    'mt6363_vrf13': ('vrf13', 'VRF13', '900000', '1810000'),
    'mt6363_vrf09': ('vrf0p9', 'VRF09', '900000', '1810000'),
    'mt6363_isink_load': ('isink-load', 'isink_load', None, None),
}
# label: (ramp-delay-us, allowed-modes, allow-set-load); vendor
# verbatim. Sem isto, trocar ramp/modes ou ligar/desligar
# allow-set-load de VBUCK/VRF passava rc=0 nos dois checkers
# (providers pina so o conjunto de regulator-compatible).
RAMP_MODES_LOAD = {
    'mt6363_vs2': ('180', '0 1 2', True),
    'mt6363_vbuck1': ('180', '0 1 2', False),
    'mt6363_vbuck2': ('200', '0 1 2', False),
    'mt6363_vbuck3': ('200', '0 1 2', False),
    'mt6363_vbuck4': ('200', '0 1 2', False),
    'mt6363_vbuck5': ('200', '0 1 2', False),
    'mt6363_vbuck6': ('300', '0 1 2', False),
    'mt6363_vbuck7': ('300', '0 1 2', False),
    'mt6363_vs1': ('180', '0 1 2', True),
    'mt6363_vs3': ('180', '0 1 2', True),
    'mt6363_vsram_digrf': ('180', '0 2', False),
    'mt6363_vsram_mdfe': ('180', '0 2', False),
    'mt6363_vsram_modem': ('180', '0 2', False),
    'mt6363_vsram_cpub': ('180', '0 2', False),
    'mt6363_vsram_cpum': ('180', '0 2', False),
    'mt6363_vsram_cpul': ('180', '0 2', False),
    'mt6363_vsram_apu': ('180', '0 2', False),
    'mt6363_vemc': ('680', '0 2', True),
    'mt6363_vcn13': ('180', '0 2', True),
    'mt6363_vtref18': ('240', '0 2', True),
    'mt6363_vaux18': ('240', '0 2', True),
    'mt6363_vcn15': ('180', '0 2', True),
    'mt6363_vufs18': ('680', '0 2', True),
    'mt6363_vio18': ('680', '0 2', True),
    'mt6363_vm18': ('280', '0 2', True),
    'mt6363_va15': ('180', '0 2', True),
    'mt6363_vrf18': ('180', '0 2', True),
    'mt6363_vrfio18': ('180', '0 2', True),
    'mt6363_vio075': ('3000', '0 2', False),
    'mt6363_vufs12': ('280', '0 2', True),
    'mt6363_va12_1': ('180', '0 2', True),
    'mt6363_va12_2': ('180', '0 2', True),
    'mt6363_vrf12': ('180', '0 2', True),
    'mt6363_vrf13': ('180', '0 2', True),
    'mt6363_vrf09': ('180', '0 2', True),
    'mt6363_isink_load': (None, None, False),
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
            ]:
        if not re.search(pat, code):
            fails.append(f"missing/wrong {what}")
    if not re.search(r"interrupt-parent = <&spmi>;\s*"
                     r"interrupts = <4 0 4>;", code):
        fails.append("want lane11 interrupts=<4 0 4> under &spmi "
                     "(3-cell), junto com mt6368 <5 0 4>")
    if re.search(r"interrupts = <4>;", code):
        fails.append("vendor 1-cell interrupts=<4> malformed")
    # Exact count, not set: pmic + regulators@30 + adc, all
    # disabled.  A set check let deleting the pmic status pass
    # (DT default is enabled), i.e. flip-by-deletion with no
    # provider/proof.
    statuses = re.findall(r'status = "([^"]+)";', code)
    if statuses != ["disabled", "disabled", "disabled"]:
        fails.append(f"status values {statuses}, want exactly "
                     '3x "disabled" (pmic + regulators@30 + adc; '
                     "checker exige disabled)")
    # AUXADC (noite-0932/05): IIO provider shape only, fail-closed.
    # Label auxadc_mt6363 (not mt6363_*) so the rail census below
    # never counts it as a 37th rail.  No reg/io-channels/channel
    # specifier may appear until SPMI reg_base + channel header
    # are proven; a consumer wiring is another lane.
    if not re.search(r"auxadc_mt6363: adc \{\s*"
                     r'compatible = "mediatek,mt6363-auxadc";\s*'
                     r"#io-channel-cells = <1>;\s*"
                     r'status = "disabled";\s*\};', code):
        fails.append("auxadc node shape wrong: want auxadc_mt6363: "
                     "adc mediatek,mt6363-auxadc "
                     "#io-channel-cells=<1> disabled")
    if "io-channels" in code.replace("#io-channel-cells", ""):
        fails.append("io-channels consumer wired in fragment; "
                     "provider-only until thermal/charger lane")
    for bad in ("regulator-always-on", "regulator-boot-on",
                "wakeup-source", "_sshub",
                "regulator-state-", "regulator-enable-delay",
                "regulator-off-on-delay", "regulator-soft-start",
                "regulator-settling-time", "regulator-pull-down",
                "regulator-active-discharge",
                "regulator-initial-mode"):
        if bad in code:
            fails.append(f"forbidden {bad} present")

    found = {}
    for m in re.finditer(r"(mt6363_\w+): ([\w-]+) \{([^}]*)\};", code):
        lbl, node, body = m.groups()
        if "{" in body:
            fails.append(f"{lbl}: nested subnode in rail (state-* sequence bypass)")
        if lbl in found:
            fails.append(f"duplicate rail label {lbl}")
        g = lambda p: (re.search(p, body).group(1)
                       if re.search(p, body) else None)
        found[lbl] = (node, g(r'regulator-compatible = "([^"]+)"'),
                      g(r"regulator-min-microvolt = <(\d+)>"),
                      g(r"regulator-max-microvolt = <(\d+)>"))
        if g(r'regulator-name = "([^"]+)"') != lbl:
            fails.append(f"{lbl}: regulator-name != label")
        # Property allowlist (vendor verbatim): anything else in a
        # rail -- vin-supply to another PMIC, *-microamp limits,
        # regulator-initial-mode/state-*, per-rail status -- arms
        # or rewires a rail this fragment must only label.  The
        # supply scan below only saw <&mt6363_*> references.
        props = set(re.findall(r"(?m)^\s*([\w-]+)\s*(?:=|;)", body))
        allowed = {"regulator-compatible", "regulator-name",
                   "regulator-min-microvolt",
                   "regulator-max-microvolt",
                   "regulator-enable-ramp-delay",
                   "regulator-allowed-modes",
                   "regulator-allow-set-load"}
        if lbl == "mt6363_isink_load":
            allowed = {"regulator-compatible", "regulator-name"}
        extra = sorted(props - allowed)
        if extra:
            fails.append(f"{lbl}: non-vendor properties {extra}")
        missing = sorted((allowed - {"regulator-allow-set-load"})
                         - props)
        if missing:
            fails.append(f"{lbl}: missing properties {missing}")
        got_rml = (g(r"regulator-enable-ramp-delay = <(\d+)>"),
                   g(r"regulator-allowed-modes = <([\d ]+)>"),
                   "regulator-allow-set-load" in props)
        if got_rml != RAMP_MODES_LOAD.get(lbl):
            fails.append(f"{lbl}: ramp/modes/load {got_rml} != "
                         f"vendor {RAMP_MODES_LOAD.get(lbl)}")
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

    supplies = re.findall(r"[\w-]+-supply = <&(mt6363_\w+)>", code)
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
