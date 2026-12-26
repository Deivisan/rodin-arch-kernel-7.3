"""PCI/PCIe estrangeiro fail-closed (lane1841, NAO-FLASHABLE, HW=0).

Rodin so tem host mediatek,mt6991-pcie (disabled no DTS, GEN3=m).
Hosts de outro SoC nao podem voltar =y/=m nem sumir sem pin: ausencia
nao e off (default/select do Kconfig decide). Pin vale so como linha
exata, uma vez, em defconfig + seed + os dois fragmentos pcie.
"""
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
CONFIGS = (
    "arch/arm64/configs/rodin_defconfig",
    "arch/arm64/configs/seed-off.config",
    "arch/arm64/configs/rodin-73-pcie.config",
    "arch/arm64/configs/rodin-73-pcie-host.config",
)
FOREIGN = (
    "PCIE_ALTERA", "PCIE_ALTERA_MSI", "PCI_HOST_THUNDER_PEM",
    "PCI_HOST_THUNDER_ECAM", "PCI_XGENE", "PCIE_XILINX", "PCI_HISI",
    "PCIE_KIRIN", "PCIE_DW_PLAT_EP",
)


def errors(lines):
    out = []
    for sym in FOREIGN:
        pin = "# CONFIG_%s is not set" % sym
        if lines.count(pin) != 1:
            out.append("%s: pin exato count=%d" % (sym, lines.count(pin)))
        for ln in lines:
            if re.match(r"CONFIG_%s=[ym]$" % sym, ln):
                out.append("%s ligado: %s" % (sym, ln))
    return out


class TestPciExt(unittest.TestCase):
    def test_configs_fail_closed(self):
        for rel in CONFIGS:
            lines = (ROOT / rel).read_text().splitlines()
            self.assertEqual(errors(lines), [], rel)
            self.assertEqual(lines.count("CONFIG_PCI=y"), 1, rel)
            self.assertEqual(
                lines.count("CONFIG_PCIE_MEDIATEK_GEN3=m"), 1, rel)
            self.assertNotIn("CONFIG_PCIE_MEDIATEK_GEN3=y", lines, rel)

    def test_dts_pcie_disabled(self):
        dtsi = (ROOT / "arch/arm64/boot/dts/mediatek/"
                "mt6899-pcie.dtsi").read_text()
        self.assertNotIn('status = "okay"', dtsi)
        self.assertGreaterEqual(dtsi.count('status = "disabled"'), 5)

    def test_ci_roda_este_teste(self):
        wf = (ROOT / ".github/workflows/mini-build.yml").read_text()
        self.assertIn("tests/test_73_real_*.py", wf)

    def test_mutacoes_reprovam(self):
        good = ["# CONFIG_%s is not set" % s for s in FOREIGN]
        self.assertEqual(errors(good), [])
        self.assertTrue(errors(good[1:]))  # pin apagado
        self.assertTrue(errors(good + ["CONFIG_PCI_HISI=m"]))
        self.assertTrue(errors(good + [good[0]]))  # duplicado
        fake = ["# nota: # CONFIG_%s is not set" % s for s in FOREIGN]
        self.assertTrue(errors(fake))  # substring em comentario nao vale


if __name__ == "__main__":
    unittest.main()
