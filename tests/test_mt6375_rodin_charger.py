#!/usr/bin/env python3
"""MT6375 charger rodin: fail-closed estatico + host + mutacoes.

Sem HW/flash/UFS/DL0.  Garante: nos disabled, probe recusa antes de
I2C, zero API de atuacao no fonte, simbolo so =m (fragmento e
rodin_defconfig, nunca =y) e que mutacao que ligaria o charger
(remover gate, injetar regmap_write, flip DTS) e detectada.
"""
import pathlib
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = (ROOT / "drivers/mfd/mt6375-rodin.c").read_text()
HDR = (ROOT / "drivers/mfd/mt6375-rodin.h").read_text()
DTSI = (ROOT / "arch/arm64/boot/dts/mediatek/"
        "mt6899-charger-battery.dtsi").read_text()

# Qualquer um destes no driver = atuacao/leitura de HW nao provada.
FORBIDDEN = (
    "regmap_write", "regmap_read", "regmap_update_bits",
    "i2c_smbus", "i2c_master_send", "i2c_master_recv",
    "mfd_add_devices", "power_supply_register",
    "devm_power_supply_register", "regulator_get",
    "devm_regulator_get", "request_irq", "devm_request_irq",
    "gpiod_set", "DEVICE_ATTR", "sysfs_create",
    "EPROBE_DEFER", "ioremap",
)


def violations(src, dtsi):
    bad = [t for t in FORBIDDEN if t in src]
    if "mt6375_rodin_probe_gate()" not in src:
        bad.append("gate-removido")
    if 'status = "okay"' in dtsi:
        bad.append("dts-okay")
    return bad


class Mt6375Rodin(unittest.TestCase):
    def test_zero_atuacao(self):
        self.assertEqual(violations(SRC, DTSI), [])

    def test_compatibles_e_endereco(self):
        for compat in ("mediatek,mt6375\"", "mediatek,mt6375-chg",
                       "mediatek,mt6375-gauge"):
            self.assertIn(compat, SRC)
            self.assertIn(compat, DTSI)
        self.assertIn("reg = <0x34>", DTSI)
        self.assertIn("#define MT6375_RODIN_I2C_ADDR\t\t0x34U", HDR)

    def test_nos_disabled(self):
        # pmic + charger + gauge (+ gauge/pumps do fragmento): nenhum okay
        self.assertNotIn('status = "okay"', DTSI)
        self.assertGreaterEqual(DTSI.count('status = "disabled"'), 5)

    def test_contrato_dos_filhos(self):
        # Presenca nao basta: filho okay/com supply/duplicado/
        # terceiro tem que gerar has_child_violation e reprovar.
        self.assertIn("has_child_violation", HDR)
        self.assertIn("mt6375_children_contract", SRC)
        self.assertIn('strcmp(status, "disabled")', SRC)
        self.assertIn("n_chg > 1 || n_gauge > 1", SRC)
        self.assertNotIn("mt6375_child_present", SRC)

    def test_gate_terminal_sem_defer(self):
        self.assertIn("return -MT6375_RODIN_ENODEV;", HDR)
        self.assertNotIn("EPROBE_DEFER", SRC + HDR)

    def test_simbolo_so_fragmento_m(self):
        frag = (ROOT / "arch/arm64/configs/"
                "rodin-73-charger-battery.config").read_text()
        self.assertIn("CONFIG_MFD_MT6375_RODIN=m", frag)
        self.assertNotIn("CONFIG_MFD_MT6375_RODIN=y", frag)
        # integrado no seed como =m (esqueleto probe -ENODEV, ver
        # check-rodin-power-fonte-unica); =y ou duplicado reprova.
        defconfig = ROOT / "arch/arm64/configs/rodin_defconfig"
        lines = [ln.strip() for ln in defconfig.read_text().splitlines()
                 if "MFD_MT6375_RODIN" in ln]
        self.assertEqual(lines, ["CONFIG_MFD_MT6375_RODIN=m"])
        kconfig = (ROOT / "drivers/mfd/Kconfig.mt6375-rodin").read_text()
        self.assertIn("config MFD_MT6375_RODIN", kconfig)
        self.assertNotIn("default y", kconfig)

    def test_host_c(self):
        with tempfile.TemporaryDirectory() as td:
            exe = pathlib.Path(td) / "host_test_mt6375_rodin"
            subprocess.run(
                ["cc", "-std=c11", "-Wall", "-Wextra", "-Werror",
                 "-I", str(ROOT / "drivers/mfd"),
                 str(ROOT / "tests/host_test_mt6375_rodin.c"),
                 "-o", str(exe)],
                check=True, capture_output=True, text=True, timeout=60)
            out = subprocess.run([str(exe)], check=True,
                                 capture_output=True, text=True, timeout=10)
            self.assertIn("MT6375_HOST_OK", out.stdout)

    def test_mutacoes_detectadas(self):
        # Injetar escrita de registrador, remover gate, flip DTS.
        self.assertIn("regmap_write",
                      violations(SRC + "\nregmap_write(r, 0, 1);\n", DTSI))
        self.assertIn("gate-removido",
                      violations(SRC.replace("mt6375_rodin_probe_gate()",
                                             "0"), DTSI))
        self.assertIn("dts-okay",
                      violations(SRC, DTSI.replace(
                          'status = "disabled"', 'status = "okay"', 1)))
        self.assertIn("power_supply_register",
                      violations(SRC + "\npower_supply_register(d, &x);\n",
                                 DTSI))


if __name__ == "__main__":
    unittest.main()
