"""PHY estrangeiro fail-closed (lane1846, NAO-FLASHABLE, HW=0).

rodin/MT6899 nao tem PHY Cadence nem Qualcomm: nenhum no DTS
mediatek/* descreve esses IPs (USB e xsphy/tphy MTK, PCIe e
mt6991-pcie-phy disabled). Os 6 simbolos abaixo vinham =m do seed
arm64/GKI no rodin_defconfig e no espelho seed-off.config, sem
fragmento nem checker que os citasse -- e o loop do mini-build.sh
exige que todo =m pedido sobreviva ao Kconfig, ou seja, o CI
forcava o estrangeiro ligado. Pin explicito "is not set" inverte:
se select/default religar, o mesmo loop reprova. Este teste roda
no job mini pelo glob tests/test_73_real_*.py do workflow.
"""
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
CONFIGS = ROOT / "arch/arm64/configs"
FOREIGN = ("PHY_CADENCE_TORRENT", "PHY_CADENCE_DPHY",
           "PHY_CADENCE_DPHY_RX", "PHY_CADENCE_SIERRA",
           "PHY_CADENCE_SALVO", "PHY_QCOM_USB_HS")
SET = re.compile(r"^CONFIG_([A-Z0-9_]+)=([ym])$")
OFF = re.compile(r"^# CONFIG_([A-Z0-9_]+) is not set$")


def foreign_values(text):
    """{simbolo: [valores]} so de linhas ancoradas exatas.

    Mencao em comentario/substring nao conta: linha que cita o
    simbolo sem ser exatamente CONFIG_X=y|m ou o pin not-set
    entra como 'malformada' e reprova (pin falso nao passa).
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


class TestPhyExt(unittest.TestCase):
    def test_defconfig_e_espelho_pinados(self):
        for name in ("rodin_defconfig", "seed-off.config"):
            text = (CONFIGS / name).read_text()
            self.assertEqual(errors(text, True), [], name)
        # O PHY MTK real nao pode cair junto no purge.
        text = (CONFIGS / "rodin_defconfig").read_text()
        for sym in ("PHY_MTK_TPHY", "PHY_MTK_XSPHY"):
            self.assertIn(f"CONFIG_{sym}=y", text.splitlines())

    def test_nenhum_fragmento_religa(self):
        files = sorted(CONFIGS.glob("*.config"))
        files.append(CONFIGS / "rodin_defconfig")
        self.assertTrue(files)
        for f in files:
            self.assertEqual(errors(f.read_text(), False), [],
                             f.name)

    def test_negativos(self):
        pin = "".join(f"# CONFIG_{s} is not set\n" for s in FOREIGN)
        self.assertEqual(errors(pin, True), [])
        for bad in (pin.replace("# CONFIG_PHY_QCOM_USB_HS is not set",
                                "CONFIG_PHY_QCOM_USB_HS=m"),
                    pin.replace("# CONFIG_PHY_CADENCE_SALVO is not set\n",
                                ""),
                    pin + "CONFIG_PHY_CADENCE_DPHY=y\n",
                    pin.replace("# CONFIG_PHY_CADENCE_TORRENT is not set",
                                "# CONFIG_PHY_CADENCE_TORRENT is not set"
                                " # confia"),
                    pin.replace("# CONFIG_PHY_CADENCE_SIERRA is not set",
                                "# CONFIG_PHY_CADENCE_SIERRA=n")):
            self.assertTrue(errors(bad, True), bad)


if __name__ == "__main__":
    unittest.main()
