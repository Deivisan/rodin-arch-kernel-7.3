# SPDX-License-Identifier: GPL-2.0
"""OPP/cpufreq MT6899 fail-closed (NAO-FLASHABLE, HW=0).

Furo fechado: mt6899-opp-cpufreq.dtsi tinha nos soltos fora de
/ { soc { } } e nunca era incluido por mt6899-rodin.dts, logo
nao entrava no DTB e dtc/CI nunca validava o fragmento. Vendor
nao tem operating-points de CPU (firmware cpufreq-hw manda);
inventar opp-hz/opp-microvolt ou ligar supply de CPU sem medir
pode sobrevoltar o SoC. Tudo disabled, sem tabela, sem supply.
"""
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
DTS = ROOT / "arch/arm64/boot/dts/mediatek"
NODES = ["performance-controller@c0dd360", "cpuhvfs@c0de750",
         "mcusys-ao-cfg@c000000", "mcusys-pll1u-top@c030000",
         "csram-sysram@11bc00", "curve-adjust@c0dfd80",
         "fdvfs@c068200"]


def strip_comments(text):
    return re.sub(r"/\*.*?\*/", "", text, flags=re.S)


def validate(rodin, opp, defconfig):
    errs = []
    if rodin.count('#include "mt6899-opp-cpufreq.dtsi"') != 1:
        errs.append("include opp ausente/duplicado em rodin.dts")
    body = strip_comments(opp)
    if not re.search(r"(?m)^/ \{\n\tsoc \{", body):
        errs.append("opp sem / { soc { } } (nos soltos nao compilam)")
    if body.count("status = \"disabled\";") != len(NODES):
        errs.append("nem todo no opp esta disabled")
    if '"okay"' in body:
        errs.append("no opp okay sem medicao HW")
    for node in NODES:
        if node not in body:
            errs.append(f"no sumiu: {node}")
    for bad in ("operating-points", "opp-hz", "opp-microvolt",
                "cpu-supply", "proc1-supply", "proc2-supply",
                "proc3-supply", "proc4-supply",
                "performance-domains", "regulator-always-on"):
        if bad in body:
            errs.append(f"acoplamento proibido sem medir: {bad}")
    if not re.search(r"(?m)^CONFIG_ARM_MEDIATEK_CPUFREQ_HW=m$", defconfig):
        errs.append("CONFIG_ARM_MEDIATEK_CPUFREQ_HW nao esta =m (canon 1768)")
    for sym in ("CONFIG_ARM_MEDIATEK_CPUFREQ", "CONFIG_CPUFREQ_DT"):
        if not re.search(rf"(?m)^# {sym} is not set$", defconfig):
            errs.append(f"{sym} nao esta explicitamente desligado")
    return errs


class OppDisabled(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rodin = (DTS / "mt6899-rodin.dts").read_text()
        cls.opp = (DTS / "mt6899-opp-cpufreq.dtsi").read_text()
        cls.defc = (ROOT / "arch/arm64/configs/rodin_defconfig").read_text()

    def test_real_fail_closed(self):
        self.assertEqual(validate(self.rodin, self.opp, self.defc), [])

    def test_negativos(self):
        cases = [
            (self.rodin.replace('#include "mt6899-opp-cpufreq.dtsi"\n', ""),
             self.opp, self.defc),
            (self.rodin, self.opp.replace('status = "disabled";', 'status = "okay";', 1),
             self.defc),
            (self.rodin, self.opp.replace("/ {\n\tsoc {", "", 1),
             self.defc),
            (self.rodin, self.opp + "\noperating-points-v2 { };\n",
             self.defc),
            (self.rodin,
             self.opp.replace('status = "disabled";',
                              'cpu-supply = <&x>;\n\t\tstatus = "disabled";',
                              1), self.defc),
            (self.rodin, self.opp,
             self.defc.replace("CONFIG_ARM_MEDIATEK_CPUFREQ_HW=m",
                               "CONFIG_ARM_MEDIATEK_CPUFREQ_HW=y")),
        ]
        for i, (r, o, d) in enumerate(cases):
            with self.subTest(caso=i):
                self.assertTrue(validate(r, o, d),
                                f"mutacao {i} passou (fail-open)")


if __name__ == "__main__":
    unittest.main()
