#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Fail-closed gate: MT6363 SPMI/regulator driver skeleton (rodin 7.3).

Complement, not duplicate: check-rodin-mt6363-disabled.py pins the
36 DTS rails, check-rodin-spmi-topology.py pins the bus/USIDs and
the upstream MFD_MT6363/REGULATOR_MT6363 off-pins, and the charger
gate covers charging.  None of them covered the driver side: the
off-pins had no symbol/object behind them, so a future flip could
claim a provider that does not exist.  This checker pins the
skeleton added with it (drivers/mfd/mt6363-rodin.{c,h}):

  1. rail table in the header == 36 DTS rails (name/min/max/
     ramp-delay/allowed-modes/allow-set-load, isink_load all
     zero/false), so the future regulator driver cannot drift
     from the vendor ranges/ops contract the DTS pins;
  2. probe gate unconditional -ENODEV, zero SPMI/regmap/regulator
     actuation APIs in the .c, compatible mediatek,mt6363 only;
  3. Kconfig fragment depends on SPMI && OF, Makefile fragment
     builds exactly mt6363-rodin.o, defconfig pins
     MFD_MT6363_RODIN off (never =y/=m);
  4. mini-build copies .c/.h, compiles the .o and runs this
     checker; overlay injector wires both fragments.
  5. IRQ spec gate: binding #interrupt-cells const 3 ==
     DTS #interrupt-cells/interrupts <4 0 4> == header
     constants, gate fail-closed (EINVAL/ENODEV/EOPNOTSUPP).
  6. binding identity: reg const cells <4 0> e interrupts
     <4 0 4> (sem isso dtbs_check aceitava USID 5/mt6368 como
     mt6363) == header USID/second-cell/regulators-reg.
HW=0, NAO-FLASHABLE: nothing here enables a rail.
"""
import argparse
import pathlib
import re
import sys

FORBIDDEN_C = ("spmi_ext_register", "regmap_", "regulator_register",
               "mfd_add_devices", "devm_regulator", "irq_domain_add",
               "of_platform_populate", "spmi_device_add")


def strip_comments(text):
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return re.sub(r"//[^\n]*", "", text)


def read(root, rel, fails):
    p = root / rel
    if not p.is_file() or not p.stat().st_size:
        fails.append(f"missing/empty {rel}")
        return ""
    return p.read_text()


def check(root):
    fails = []
    hdr = read(root, "drivers/mfd/mt6363-rodin.h", fails)
    src = read(root, "drivers/mfd/mt6363-rodin.c", fails)
    kcfg = read(root, "drivers/mfd/Kconfig.mt6363-rodin", fails)
    mk = read(root, "drivers/mfd/Makefile.mt6363-rodin", fails)
    dts = strip_comments(read(
        root, "arch/arm64/boot/dts/mediatek/mt6899-mt6363.dtsi", fails))
    defcfg = read(root, "arch/arm64/configs/rodin_defconfig", fails)
    mini = read(root, "scripts/ci/mini-build.sh", fails)
    inject = read(root, "scripts/ci/inject_mt6899_overlay.py", fails)
    binding = read(root, "Documentation/devicetree/bindings/mfd/"
                   "mediatek,mt6363.yaml", fails)
    if fails:
        return fails

    dts_rails = {}
    for m in re.finditer(r"(mt6363_\w+): [\w-]+ \{([^}]*)\};", dts):
        lbl, body = m.groups()
        g = lambda p: (int(re.search(p, body).group(1))
                       if re.search(p, body) else 0)
        modes = re.search(r"regulator-allowed-modes = <([\d ]+)>", body)
        mask = (sum(1 << int(x) for x in modes.group(1).split())
                if modes else 0)
        dts_rails[lbl] = (g(r"regulator-min-microvolt = <(\d+)>"),
                          g(r"regulator-max-microvolt = <(\d+)>"),
                          g(r"regulator-enable-ramp-delay = <(\d+)>"),
                          mask, "regulator-allow-set-load;" in body)
    hdr_rails = {name: (int(lo), int(hi), int(ramp), int(mask),
                        load == "true")
                 for name, lo, hi, ramp, mask, load in re.findall(
                     r'\{\s*"(mt6363_\w+)",\s*(\d+)U,\s*(\d+)U,\s*'
                     r'(\d+)U,\s*(\d+)U,\s*(true|false)\s*\}', hdr)}
    for name, (lo, hi, ramp, mask, load) in hdr_rails.items():
        if lo > hi:
            fails.append(f"rail {name} inverted range {lo}>{hi}")
        if bool(lo or hi) != bool(ramp and mask):
            fails.append(f"rail {name} range/ramp/modes inconsistent")
    if len(dts_rails) != 36:
        fails.append(f"DTS rails={len(dts_rails)}, want 36")
    if hdr_rails != dts_rails:
        diff = sorted(set(hdr_rails) ^ set(dts_rails)) or sorted(
            k for k in dts_rails if hdr_rails.get(k) != dts_rails[k])
        fails.append(f"header rail table != DTS rails: {diff}")

    code = strip_comments(src)
    hdr_code = strip_comments(hdr)
    for bad in FORBIDDEN_C:
        if bad in code or bad in hdr_code:
            fails.append(f"actuation API {bad} in mt6363-rodin.c/.h")
    # Presenca nao basta: compatible extra (inclusive via macro)
    # reivindica no vizinho (ex.: USID 5/mt6368) sem lane propria.
    compats = re.findall(r'\.compatible\s*=\s*"([^"]+)"', code)
    if compats != ["mediatek,mt6363"] or \
            len(re.findall(r"\.compatible\s*=", code)) != 1:
        fails.append(f"of_match compatibles {compats} != "
                     "[mediatek,mt6363] exato")
    if code.count("module_spmi_driver(") != 1:
        fails.append("module_spmi_driver != 1")
    # Sucesso disfarcado: trocar o gate por 0 ou somar return 0
    # bindava provider inexistente; so as 3 recusas do probe e o
    # return do helper de supply podem existir no .c.
    if len(re.findall(r"\breturn\b", code)) != 4 or \
            code.count("return dev_err_probe(dev, -ENODEV,") != 1 or \
            code.count("return dev_err_probe(dev, ret,") != 1 or \
            code.count("return dev_err_probe(dev, "
                       "mt6363_rodin_probe_gate(),") != 1 or \
            re.search(r"return\s*\(?\s*-?\s*(?:0[xX][0-9a-fA-F]+|"
                      r"0[0-9]*|false)\s*\)?\s*;", code):
        fails.append("probe .c fora das 3 recusas dev_err_probe "
                     "(return 0/gate trocado?)")
    if not re.search(r"mt6363_rodin_probe_gate\(void\)\s*\{\s*"
                     r"return -MT6363_RODIN_ENODEV;\s*\}", hdr_code):
        fails.append("probe gate not unconditional -ENODEV")
    # Filhos exatos do binding/DTS: regulators@30 + adc auxadc
    # disabled; contrato child_count==1 reprovava o DTS perfeito
    # e nao distinguia adc legitimo de filho extra sem provider.
    for needle, where in [("c->child_count != 2U", hdr_code),
                          ("c->auxadc_child_count != 1U", hdr_code),
                          ("!c->auxadc_ok", hdr_code),
                          ("!c->regulators_disabled", hdr_code),
                          ('"mediatek,mt6363-auxadc"', code),
                          ("contract.auxadc_child_count++", code),
                          ("of_node_full_name(child)", code)]:
        if needle not in where:
            fails.append(f"contrato filhos mt6363 sem {needle}")
    # name omite unit-address: comparar child->name com
    # "regulators@30" nunca casa e mente o contrato.
    if 'child->name, "regulators@30"' in code:
        fails.append("regulators_name_ok via child->name (sem @30)")
    if not re.search(r'auxadc_mt6363: adc \{\s*compatible = '
                     r'"mediatek,mt6363-auxadc";\s*'
                     r'#io-channel-cells = <1>;\s*'
                     r'status = "disabled";', dts):
        fails.append("DTS adc auxadc disabled/#io-channel-cells drift")

    if "config MFD_MT6363_RODIN" not in kcfg or \
            "depends on SPMI && OF" not in kcfg:
        fails.append("Kconfig fragment symbol/deps wrong")
    if mk.strip() != "obj-$(CONFIG_MFD_MT6363_RODIN)\t+= mt6363-rodin.o":
        fails.append("Makefile fragment != single mt6363-rodin.o")
    if re.search(r"^CONFIG_MFD_MT6363_RODIN=[ym]$", defcfg, re.M):
        fails.append("CONFIG_MFD_MT6363_RODIN armed in defconfig")
    if "# CONFIG_MFD_MT6363_RODIN is not set" not in defcfg:
        fails.append("defconfig off-pin MFD_MT6363_RODIN missing")

    # IRQ spec gate: binding/DTS/header tem que concordar no
    # <4 0 4> de 3 celulas; drift em qualquer um reprova.
    if not re.search(r'"#interrupt-cells":\s*\n\s*const: 3\b', binding):
        fails.append("binding #interrupt-cells const 3 missing")
    if "interrupt-controller;" not in dts or \
            "#interrupt-cells = <3>;" not in dts:
        fails.append("DTS interrupt-controller/#interrupt-cells drift")
    irq = re.search(r"interrupts = <(\d+) (\d+) (\d+)>;", dts)
    if not irq or tuple(map(int, irq.groups())) != (4, 0, 4):
        fails.append("DTS interrupts != <4 0 4>")
    for const, val in [("MT6363_RODIN_IRQ_CELLS", "3U"),
                       ("MT6363_RODIN_IRQ_PERIPHERAL", "0U"),
                       ("MT6363_RODIN_IRQ_FLAGS", "4U")]:
        if not re.search(rf"#define {const}\s+{val}\b", hdr):
            fails.append(f"header {const} != {val}")
    gate = re.search(r"mt6363_rodin_irq_spec_gate\(.*?^}",
                     strip_comments(hdr), re.M | re.S)
    if not gate or "-MT6363_RODIN_EINVAL" not in gate.group(0) or \
            "-MT6363_RODIN_ENODEV" not in gate.group(0) or \
            "-MT6363_RODIN_EOPNOTSUPP" not in gate.group(0):
        fails.append("irq_spec_gate missing/not fail-closed")
    if "irq_domain_add" in strip_comments(hdr):
        fails.append("irq_domain_add in header (domain not proven)")
    # Identidade no binding, nao so shape: sem const cells o
    # dtbs_check aceitava reg/interrupts de outro USID (5 =
    # mt6368) num no mediatek,mt6363; DTS/header ja pinnavam.
    for prop, cells in [("reg", (4, 0)), ("interrupts", (4, 0, 4))]:
        pat = (rf"^  {prop}:\n    items:\n"
               r"      - items:\n" +
               "".join(rf"          - const: {c}\n" for c in cells))
        if not re.search(pat, binding, re.M):
            fails.append(f"binding {prop} const cells {cells} missing")
    for const, val in [("MT6363_RODIN_USID", "4U"),
                       ("MT6363_RODIN_REG_SECOND_CELL", "0U"),
                       ("MT6363_RODIN_REGULATORS_REG", "0x30U")]:
        if not re.search(rf"#define {const}\s+{val}\b", hdr):
            fails.append(f"header {const} != {val}")
    for needle, where in [
            ("drivers/mfd/mt6363-rodin.c", mini),
            ("drivers/mfd/mt6363-rodin.h", mini),
            ("drivers/mfd/mt6363-rodin.o", mini),
            ("check-rodin-mt6363-spmi-regulator-driver.py", mini),
            ("drivers/mfd/Kconfig.mt6363-rodin", inject),
            ("drivers/mfd/Makefile.mt6363-rodin", inject)]:
        if needle not in where:
            fails.append(f"{needle} not wired in CI overlay/mini-build")
    return fails


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(
        pathlib.Path(__file__).resolve().parent.parent))
    args = ap.parse_args()
    fails = check(pathlib.Path(args.root))
    for f in fails:
        print(f"FAIL: {f}")
    if fails:
        return 1
    print("verify OK: mt6363 SPMI/regulator skeleton fail-closed, "
          "36 rails (range/ramp/modes/load) == DTS, probe -ENODEV, "
          "irq spec <4 0 4>/3 cells gate, symbol off, CI wired")
    return 0


if __name__ == "__main__":
    sys.exit(main())
