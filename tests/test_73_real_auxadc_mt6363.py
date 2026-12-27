#!/usr/bin/env python3
"""AUXADC MT6363 (noite-0932/05): no adc disabled + pins off.

Furo: o MT6363 nao tinha no auxadc, o binding MFD
(additionalProperties: false, filho unico regulators@30) proibia
descreve-lo e CONFIG_MT6359_AUXADC (driver upstream
mt6359-auxadc.c, que binda mediatek,mt6363-auxadc; nao existe
CONFIG_MT6363_ADC) nao tinha pin em defconfig/seed-off/hwmon-ext:
flip de status ou default/select ligava IIO sem censo.  E IIO,
nao hwmon: nenhum compatible hwmon, HWMON/SENSORS_IIO_HWMON off.
NAO-FLASHABLE, HW=0: tudo disabled/off, sem consumidor
io-channels, sem reg inventado.
"""
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
DTSI = ROOT / "arch/arm64/boot/dts/mediatek/mt6899-mt6363.dtsi"
MFD = (ROOT / "Documentation/devicetree/bindings/mfd/"
       "mediatek,mt6363.yaml")
ADC = (ROOT / "Documentation/devicetree/bindings/iio/adc/"
       "mediatek,mt6359-auxadc.yaml")
CONFIGS = ("rodin_defconfig", "seed-off.config",
           "rodin-73-hwmon-ext.config")


def code(text):
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return re.sub(r"//[^\n]*", "", text)


def check(dtsi, mfd, adc, configs):
    fails = []
    c = code(dtsi)
    if not re.search(r"auxadc_mt6363: adc \{\s*"
                     r'compatible = "mediatek,mt6363-auxadc";\s*'
                     r"#io-channel-cells = <1>;\s*"
                     r'status = "disabled";\s*\};', c):
        fails.append("no adc shape")
    if re.findall(r'status = "([^"]+)";', c) != ["disabled"] * 3:
        fails.append("statuses != 3x disabled")
    if "io-channels" in c.replace("#io-channel-cells", ""):
        fails.append("io-channels consumer wired")
    if "hwmon" in c:
        fails.append("compatible hwmon no fragmento")
    for needle in ("adc:", "$ref: /schemas/iio/adc/"
                   "mediatek,mt6359-auxadc.yaml#", "  - adc\n"):
        if needle not in mfd:
            fails.append(f"binding mfd sem {needle!r}")
    for needle in ("const: mediatek,mt6363-auxadc",
                   '"#io-channel-cells":', "const: 1",
                   "const: disabled", "unevaluatedProperties: false"):
        if needle not in adc:
            fails.append(f"binding adc sem {needle!r}")
    for name, text in configs.items():
        pins = re.findall(r"(?m)^# CONFIG_MT6359_AUXADC is not set$",
                          text)
        if len(pins) != 1:
            fails.append(f"{name}: pin MT6359_AUXADC x{len(pins)}")
        if re.search(r"(?m)^CONFIG_(MT6359_AUXADC|MT6363_ADC)=", text):
            fails.append(f"{name}: AUXADC ligado")
    return fails


class TestAuxadcMt6363(unittest.TestCase):
    def texts(self):
        return (DTSI.read_text(), MFD.read_text(), ADC.read_text(),
                {n: (ROOT / "arch/arm64/configs" / n).read_text()
                 for n in CONFIGS})

    def test_real_tree_ok(self):
        self.assertEqual(check(*self.texts()), [])

    def test_mutations_rejected(self):
        dtsi, mfd, adc, configs = self.texts()
        muts = [
            (dtsi.replace("#io-channel-cells = <1>;",
                          "#io-channel-cells = <2>;"), mfd, adc, configs),
            (dtsi.replace('status = "disabled";\n\t\t};\n\t};',
                          'status = "okay";\n\t\t};\n\t};'),
             mfd, adc, configs),
            (dtsi, mfd.replace("  - adc\n", ""), adc, configs),
            (dtsi, mfd, adc.replace("const: disabled",
                                    "const: okay"), configs),
        ]
        bad = dict(configs)
        bad["rodin_defconfig"] = bad["rodin_defconfig"].replace(
            "# CONFIG_MT6359_AUXADC is not set",
            "CONFIG_MT6359_AUXADC=m")
        muts.append((dtsi, mfd, adc, bad))
        for mut in muts:
            self.assertTrue(check(*mut), mut[0][:80])


if __name__ == "__main__":
    unittest.main()
