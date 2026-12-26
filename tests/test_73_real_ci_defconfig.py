"""Guardas reais da lane 73-real-ci-defconfig (NAO-FLASHABLE, HW=0).

Nao e checker de desenho: le os arquivos que o CI consome e falha se
defconfig/DTS/workflow regredirem para papel ou fail-open. A prova de
compilacao (Kconfig/objeto/dtc/checkpatch) e do job kernel-mini.
"""
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
DEFCONFIG = ROOT / "arch/arm64/configs/rodin_defconfig"
DTS = ROOT / "arch/arm64/boot/dts/mediatek/mt6899-rodin.dts"
SCRIPT = ROOT / "scripts/ci/mini-build.sh"
WORKFLOWS = sorted((ROOT / ".github/workflows").glob("*.yml"))


class TestRealCiDefconfig(unittest.TestCase):
    def test_defconfig_simbolos_reais_7311(self):
        text = DEFCONFIG.read_text()
        self.assertIn("NAO-FLASHABLE", text)
        # Nomes que nao existem no Kconfig v7.3.11 nao voltam.
        for bogus in ("CONFIG_SERIAL_8250_MTK=", "CONFIG_MTK_WATCHDOG=",
                      "CONFIG_PINCTRL_MEDIATEK=", "CONFIG_COMMON_CLK_MEDIATEK="):
            self.assertNotIn(bogus, text)
        for real in ("CONFIG_ARCH_MEDIATEK=y", "CONFIG_SERIAL_8250_MT6577=y",
                     "CONFIG_MEDIATEK_WATCHDOG=y", "CONFIG_SCSI_UFS_MEDIATEK=y",
                     "CONFIG_PHY_MTK_XSPHY=y", "CONFIG_NR_CPUS=8",
                     'CONFIG_LOCALVERSION="-rodin-7.3-nao-flashable"'):
            self.assertIn(real, text)
        symbols = [ln for ln in text.splitlines() if ln.startswith("CONFIG_")]
        self.assertEqual(len(symbols), len(set(symbols)), "simbolo duplicado")

    def test_dts_so_uart_okay(self):
        text = DTS.read_text()
        self.assertIn("NAO-FLASHABLE", text)
        self.assertEqual(text.count('status = "okay"'), 1)
        # Consolidada: compatible vive no .dtsi do SoC, board so
        # referencia/override; uart0 segue unico okay.
        dtsi = (DTS.parent / "mt6899.dtsi").read_text()
        self.assertIn('"mediatek,mt6577-uart"', dtsi)
        self.assertEqual(dtsi.count('status = "okay"'), 1)
        self.assertIn("0x11001000", text)
        self.assertIn("GIC_SPI 761", text)

    def test_ci_fail_closed(self):
        self.assertTrue(WORKFLOWS, "sem workflow")
        for wf in WORKFLOWS:
            text = wf.read_text()
            self.assertNotRegex(text, r"\|\|\s*true")
            self.assertNotIn("continue-on-error: true", text)
            self.assertNotIn("pull_request_target", text)
            self.assertNotRegex(text, r"uses:\s*\S+@v\d+\s*$", )
        mini = (ROOT / ".github/workflows/mini-build.yml").read_text()
        self.assertIn("permissions:\n  contents: read", mini)
        self.assertIn("persist-credentials: false", mini)
        # QEMU: workflow fail-closed da consolidada, nunca fake.
        qemu = (ROOT / ".github/workflows/qemu-smoke.yml").read_text()
        self.assertIn("permissions:\n  contents: read", qemu)
        self.assertIn("persist-credentials: false", qemu)
        self.assertIn("scripts/qemu-smoke-rodin.sh --self-test", qemu)
        self.assertIn("exit 1", qemu)
        self.assertNotIn("/dev/null", qemu)
        self.assertNotIn("QEMU_SMOKE_OK", qemu)

    def test_script_pin_e_etapas(self):
        text = SCRIPT.read_text()
        self.assertIn("set -euo pipefail", text)
        self.assertNotRegex(text, r"\|\|\s*true")
        self.assertIn("5e357b17c0c27529e0b1b9f1cf9abac3050b4d6f", text)
        for etapa in ("rodin_defconfig", "8250_mtk.o", "mtk_wdt.o",
                      "ufs-mediatek.o", "phy-mtk-xsphy.o",
                      "mt6899-rodin.dtb", "checkpatch.pl"):
            self.assertIn(etapa, text)


if __name__ == "__main__":
    unittest.main()
