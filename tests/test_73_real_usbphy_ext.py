"""USB PHY/Type-C estrangeiro residual fail-closed (lane1881).

NAO-FLASHABLE, HW=0. rodin/MT6899 USB e MTU3+mtk-xhci+xsphy/tphy,
sem no DTS ptn3222/ptn5150/cros-ec/can-transceiver/hdmi/displayport
(busca de codigo na base: 0 hits em arch/arm64/boot/dts). Distinto
de 1811 (pilha TYPEC_TCPM/TCPCI/UCSI/mux), 1846 (PHY Cadence/Qcom)
e 1866 (CDNS3/MUSB/CHIPIDEA): sobravam 6 simbolos ligados =m/=y so
no rodin_defconfig e no espelho seed-off.config, sem fragmento,
checker ou teste que os citasse -- e o loop do mini-build.sh exige
que todo =m/=y pedido sobreviva ao Kconfig, forcando o estrangeiro
ligado. Pin explicito "is not set" nos tres arquivos inverte: se
select/default religar, o mesmo loop reprova. O checker USB (antes
orfao: mini-build so chamava o de audio) passa a ser chamado e a
exigir os pins em espelho fragmento==defconfig==seed.
"""
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
CONFIGS = ROOT / "arch/arm64/configs"
FOREIGN = ("PHY_CAN_TRANSCEIVER", "PHY_NXP_PTN3222", "PHY_MTK_HDMI",
           "PHY_MTK_DP", "EXTCON_PTN5150", "EXTCON_USBC_CROS_EC")
SET = re.compile(r"^CONFIG_([A-Z0-9_]+)=([ym])$")
OFF = re.compile(r"^# CONFIG_([A-Z0-9_]+) is not set$")


def foreign_values(text):
    """{simbolo: [valores]} so de linhas ancoradas exatas.

    Substring nao conta nem esconde: CONFIG_PHY_MTK_DPHY... nao e
    PHY_MTK_DP, e linha que cita o simbolo sem ser exatamente
    CONFIG_X=y|m ou o pin not-set entra como 'malformada'.
    """
    found = {sym: [] for sym in FOREIGN}
    for line in text.splitlines():
        m = SET.match(line) or OFF.match(line)
        if m and m.group(1) in found:
            found[m.group(1)].append(
                m.group(2) if SET.match(line) else "n")
        elif any(re.search(rf"\bCONFIG_{sym}\b", line)
                 for sym in FOREIGN):
            for sym in FOREIGN:
                if re.search(rf"\bCONFIG_{sym}\b", line):
                    found[sym].append("malformada")
    return found


def errors(text, require_pin):
    errs = []
    for sym, vals in foreign_values(text).items():
        if any(v in ("y", "m", "malformada") for v in vals):
            errs.append(f"CONFIG_{sym} ligado/malformado: {vals}")
        if len(vals) > 1:
            errs.append(f"CONFIG_{sym} duplicado: {vals}")
        if require_pin and vals != ["n"]:
            errs.append(f"CONFIG_{sym} sem pin not-set unico: {vals}")
    return errs


class TestUsbPhyExt(unittest.TestCase):
    def test_defconfig_seed_fragmento_pinados(self):
        for name in ("rodin_defconfig", "seed-off.config",
                     "rodin-73-usb.config"):
            text = (CONFIGS / name).read_text()
            self.assertEqual(errors(text, True), [], name)
        # O PHY MTK real e a classe TYPEC nao caem no purge.
        text = (CONFIGS / "rodin_defconfig").read_text()
        for sym in ("PHY_MTK_TPHY", "PHY_MTK_XSPHY", "TYPEC"):
            self.assertIn(f"CONFIG_{sym}=y", text.splitlines())

    def test_nenhum_fragmento_religa(self):
        files = sorted(CONFIGS.glob("*.config"))
        files.append(CONFIGS / "rodin_defconfig")
        self.assertTrue(files)
        for f in files:
            self.assertEqual(errors(f.read_text(), False), [],
                             f.name)

    def test_checker_ligado_no_mini_build(self):
        checker = (ROOT / "scripts/check-rodin-usb-disabled.py"
                   ).read_text()
        for sym in FOREIGN:
            self.assertIn(f'"CONFIG_{sym}": None', checker)
        mini = (ROOT / "scripts/ci/mini-build.sh").read_text()
        self.assertIn("check-rodin-usb-disabled.py", mini)

    def test_negativos(self):
        pin = "".join(f"# CONFIG_{s} is not set\n" for s in FOREIGN)
        self.assertEqual(errors(pin, True), [])
        # Substring vizinha legitima nao reprova nem satisfaz pin.
        self.assertEqual(errors(
            pin + "# CONFIG_PHY_MTK_MIPI_DPHY_MT6899 is not set\n",
            True), [])
        for bad in (pin.replace("# CONFIG_PHY_NXP_PTN3222 is not set",
                                "CONFIG_PHY_NXP_PTN3222=m"),
                    pin.replace("# CONFIG_EXTCON_PTN5150 is not set\n",
                                ""),
                    pin + "CONFIG_EXTCON_USBC_CROS_EC=y\n",
                    pin.replace("# CONFIG_PHY_MTK_DP is not set",
                                "# CONFIG_PHY_MTK_DPHY is not set"),
                    pin.replace("# CONFIG_PHY_CAN_TRANSCEIVER is not set",
                                "# CONFIG_PHY_CAN_TRANSCEIVER is not set"
                                " # confia"),
                    pin.replace("# CONFIG_PHY_MTK_HDMI is not set",
                                "# CONFIG_PHY_MTK_HDMI=n")):
            self.assertTrue(errors(bad, True), bad)


if __name__ == "__main__":
    unittest.main()
