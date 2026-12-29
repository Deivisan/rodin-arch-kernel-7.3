#!/usr/bin/env python3
"""IRQ double-claim DTS (vigia-0405 lane6): base real passa,
mutante de cada classe reprova. NAO-FLASHABLE, HW=0, sem flip."""
import importlib.util
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location(
    "irq_doubleclaim",
    ROOT / "scripts/check-rodin-dts-irq-doubleclaim.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


def load():
    dts = ROOT / "arch/arm64/boot/dts/mediatek"
    files = {p.name: p.read_text()
             for p in sorted(dts.glob("*.dts*"))}
    defconfig = (ROOT / "arch/arm64/configs/rodin_defconfig"
                 ).read_text()
    return files, defconfig


class IrqDoubleclaim(unittest.TestCase):
    def run_mut(self, mutate):
        files, defconfig = load()
        before = (dict(files), defconfig)
        files, defconfig = mutate(files, defconfig)
        self.assertNotEqual((files, defconfig), before,
                            "mutante no-op: needle nao casa o real")
        return mod.check_texts(files, defconfig)[0]

    def assertFails(self, mutate, needle):
        errors = self.run_mut(mutate)
        self.assertTrue(any(needle in e for e in errors),
                        f"{needle!r} nao em {errors}")

    def test_base_real_passes(self):
        files, defconfig = load()
        errors, census = mod.check_texts(files, defconfig)
        self.assertEqual(errors, [])
        self.assertEqual(census["spi"], 62)
        self.assertEqual(census["ppi"], 5)
        self.assertEqual(census["uart0_spi"], 761)

    def test_duplica_spi_do_uart0(self):
        # Furo medido em 06681ae: apu_wdt 271->761 passava em
        # okay-driver/arity/status-enum/apu/phandles/integrity.
        def mut(files, defconfig):
            name = "mt6899-apu.dtsi"
            assert files[name].count("GIC_SPI 271") == 1
            files[name] = files[name].replace(
                "GIC_SPI 271", "GIC_SPI 761")
            return files, defconfig
        self.assertFails(mut, "double-claim GIC_SPI 761")

    def test_spi_novo_sem_censo(self):
        def mut(files, defconfig):
            name = "mt6899-apu.dtsi"
            files[name] = files[name].replace(
                "GIC_SPI 271", "GIC_SPI 999")
            return files, defconfig
        self.assertFails(mut, "fora do censo")

    def test_spi_apagado(self):
        def mut(files, defconfig):
            name = "mt6899-apu.dtsi"
            files[name] = files[name].replace(
                "GIC_SPI 271", "GIC_SPI 291")
            return files, defconfig
        self.assertFails(mut, "double-claim GIC_SPI 291")

    def test_ppi_duplicado(self):
        def mut(files, defconfig):
            name = "mt6899.dtsi"
            assert files[name].count("GIC_PPI 13") == 1
            files[name] = files[name].replace(
                "GIC_PPI 13", "GIC_PPI 14")
            return files, defconfig
        self.assertFails(mut, "double-claim GIC_PPI 14")

    def test_comentario_nao_conta(self):
        files, defconfig = load()
        name = "mt6899-apu.dtsi"
        files[name] += "\n/* GIC_SPI 761 em comentario */\n"
        errors, _census = mod.check_texts(files, defconfig)
        self.assertEqual(errors, [])

    def test_defconfig_sem_driver_uart0(self):
        def mut(files, defconfig):
            assert "CONFIG_SERIAL_8250_MT6577=y" in defconfig
            return files, defconfig.replace(
                "CONFIG_SERIAL_8250_MT6577=y",
                "# CONFIG_SERIAL_8250_MT6577 is not set")
        self.assertFails(mut, "SERIAL_8250_MT6577")


if __name__ == "__main__":
    unittest.main()
