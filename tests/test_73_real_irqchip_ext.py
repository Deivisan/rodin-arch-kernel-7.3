"""Lane1853: irqchip estrangeiro fail-closed (NAO-FLASHABLE, HW=0).

XILINX_INTC e bool (drivers/irqchip/Kconfig, depende OF_ADDRESS, so
arch/microblaze seleciona): =y linka no Image e registra
IRQCHIP_DECLARE xlnx,xps-intc-1.00.a/xlnx,opb-intc-1.00.c, mas o
MT6899 nao tem esse no -- o controlador do rodin e o arm,gic-v3.
Pin exato nos dois configs + negativo no .config resolvido do
mini-build (select/default invisivel nao religa em silencio).
"""
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
PIN = "# CONFIG_XILINX_INTC is not set"
CONFIGS = (ROOT / "arch/arm64/configs/rodin_defconfig",
           ROOT / "arch/arm64/configs/seed-off.config")


class TestIrqchipExt(unittest.TestCase):
    def test_pin_exato_nos_dois_configs(self):
        for cfg in CONFIGS:
            lines = cfg.read_text().splitlines()
            # linha exata 1x: pin citado em comentario nao conta
            self.assertEqual(lines.count(PIN), 1, cfg.name)
            self.assertFalse(
                [l for l in lines
                 if re.fullmatch(r"CONFIG_XILINX_INTC=[ym]", l)],
                cfg.name)

    def test_mini_build_negativo_resolvido(self):
        script = (ROOT / "scripts/ci/mini-build.sh").read_text()
        self.assertIn(
            "grep -qxE 'CONFIG_XILINX_INTC=[ym]' \"$OUT/.config\"",
            script)

    def test_sem_no_xilinx_no_dts(self):
        dts_dir = ROOT / "arch/arm64/boot/dts/mediatek"
        files = sorted(dts_dir.glob("mt6899*.dts*"))
        self.assertTrue(files)
        for f in files:
            text = f.read_text()
            self.assertNotIn("xlnx,xps-intc", text, f.name)
            self.assertNotIn("xlnx,opb-intc", text, f.name)


if __name__ == "__main__":
    unittest.main()
