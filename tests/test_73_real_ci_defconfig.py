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
                     "# CONFIG_MEDIATEK_WATCHDOG is not set",
                     "CONFIG_PHY_MTK_XSPHY=y", "CONFIG_NR_CPUS=8",
                     'CONFIG_LOCALVERSION="-rodin-7.3-nao-flashable"'):
            self.assertIn(real, text)
        symbols = [ln for ln in text.splitlines() if ln.startswith("CONFIG_")]
        self.assertEqual(len(symbols), len(set(symbols)), "simbolo duplicado")

    def test_host_virt_off_sem_el2_provado(self):
        # lane1809: EL2/hyp sem prova (HW=0, GIC sem ITS) => host
        # KVM/pKVM/Xen/vhost/stage2 off explicito nos dois espelhos;
        # guest virtio/vsock do smoke QEMU segue ligado.
        for cfg in (DEFCONFIG, DEFCONFIG.parent / "seed-off.config"):
            text = cfg.read_text()
            for sym in ("VIRTUALIZATION", "KVM", "PTDUMP_STAGE2_DEBUGFS",
                        "XEN", "XEN_GNTDEV", "XEN_GRANT_DEV_ALLOC",
                        "VHOST_VSOCK", "PARAVIRT_TIME_ACCOUNTING"):
                self.assertIn(f"# CONFIG_{sym} is not set", text, cfg.name)
                self.assertNotRegex(text, rf"(?m)^CONFIG_{sym}=")
            self.assertNotIn("kvm-arm.mode=", text)
            self.assertIn("CONFIG_VIRTIO_MMIO=y", text)
            self.assertIn("CONFIG_VSOCKETS=y", text)
        self.assertIn("host-virt", SCRIPT.read_text())
    def test_efi_acpi_fail_closed(self):
        # Lane1822: rodin e DT/LK, presenca UEFI/ACPI null (w9-efi9).
        # EFI default y no arm64: off tem que ser explicito nos dois
        # arquivos espelho, e nenhum simbolo da familia pode ligar
        # (capsule loader escreve em firmware; ACPI compete com DT).
        seed = ROOT / "arch/arm64/configs/seed-off.config"
        ligado = re.compile(
            r"^CONFIG_(ACPI|EFI|EFIVAR)[A-Z0-9_]*=[ym]$"
            r"|^CONFIG_[A-Z0-9_]*(_ACPI|_EFI)=[ym]$", re.M)
        for path in (DEFCONFIG, seed):
            text = path.read_text()
            for sym in ("CONFIG_ACPI", "CONFIG_EFI", "CONFIG_EFI_STUB",
                        "CONFIG_EFI_CAPSULE_LOADER", "CONFIG_EFIVAR_FS",
                        "CONFIG_FB_EFI"):
                self.assertIn(f"# {sym} is not set", text,
                              f"{path.name}: {sym} sem off explicito")
            self.assertIsNone(ligado.search(text),
                              f"{path.name}: EFI/ACPI ligado")
        script = SCRIPT.read_text()
        self.assertIn("EFI/ACPI fail-closed", script)
        self.assertIn("CONFIG_(ACPI|EFI)=[ym]", script)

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
        mini = (ROOT / ".github/workflows/ci-build.yml").read_text()
        self.assertIn("permissions:\n  contents: read", mini)
        self.assertIn("persist-credentials: false", mini)
        # QEMU: workflow fail-closed da consolidada, nunca fake.
        qemu = (ROOT / ".github/workflows/qemu-smoke.yml").read_text()
        self.assertIn("permissions:\n  contents: read", qemu)
        self.assertIn("persist-credentials: false", qemu)
        self.assertIn("scripts/qemu-smoke-rodin.sh --self-test", qemu)
        self.assertIn("exit 1", qemu)
        self.assertNotIn("/dev/null", qemu)
        # noite-0621: qemu-smoke virou boot virt real; o pin antigo
        # (sem QEMU_SMOKE_OK, era so self-test) ficou defasado.
        # Marcador so vale assertado via grep no stdout/log da
        # rodada; echo solto do marcador = fake smoke, proibido.
        self.assertIn('grep -q "QEMU_SMOKE_OK"', qemu)
        self.assertIn('grep -aq "Linux version 7.3"', qemu)
        self.assertIn('grep -aq "Run /init"', qemu)
        self.assertIn('grep -aq "RODIN_INITRAMFS_OK"', qemu)
        self.assertNotIn('echo "QEMU_SMOKE_OK"', qemu)

    def test_script_pin_e_etapas(self):
        text = SCRIPT.read_text()
        self.assertIn("set -euo pipefail", text)
        self.assertNotRegex(text, r"\|\|\s*true")
        self.assertIn("5e357b17c0c27529e0b1b9f1cf9abac3050b4d6f", text)
        for etapa in ("rodin_defconfig", "8250_mtk.o", "mtk_wdt.o",
                      "phy-mtk-xsphy.o",
                      "mt6899-rodin.dtb", "checkpatch.pl"):
            self.assertIn(etapa, text)


if __name__ == "__main__":
    unittest.main()
