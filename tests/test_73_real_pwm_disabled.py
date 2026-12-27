#!/usr/bin/env python3
# Testes lane1804: checker PWM fail-closed (NAO-FLASHABLE, HW=0).
# Fixture sintetica minima montada aqui; negativos mutam 1 coisa.
import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
CHECKER = ROOT / "scripts" / "check-rodin-pwm-disabled.py"
OFF = ("PWM_MEDIATEK PWM_MTK_DISP PWM_CROS_EC PWM_XILINX BACKLIGHT_PWM "
       "BACKLIGHT_GPIO BACKLIGHT_QCOM_WLED BACKLIGHT_LP855X LEDS_PWM "
       "LEDS_PWM_MULTICOLOR INPUT_PWM_BEEPER INPUT_PWM_VIBRA").split()
DEFCONFIG = ("CONFIG_PWM=y\nCONFIG_BACKLIGHT_CLASS_DEVICE=y\n"
             "# CONFIG_COMMON_CLK_PWM is not set\n" + "".join(
                 f"# CONFIG_{s} is not set\n" for s in OFF))
SENSORS = ('/ {\n\tirtx_pwm: irtx-pwm {\n'
           '\t\tcompatible = "mediatek,irtx-pwm";\n'
           "\t\tpwm-ch = <0>;\n\t\tpwm-data-invert = <0>;\n"
           '\t\tstatus = "disabled";\n\t};\n};\n')
BOARD = '&irtx_pwm {\n\tstatus = "disabled";\n};\n'


def run(defconfig=DEFCONFIG, sensors=SENSORS, board=BOARD,
        seed=DEFCONFIG, fragment="# CONFIG_PWM_MEDIATEK is not set\n"):
    with tempfile.TemporaryDirectory() as td:
        r = pathlib.Path(td)
        (r / "arch/arm64/configs").mkdir(parents=True)
        dts = r / "arch/arm64/boot/dts/mediatek"
        dts.mkdir(parents=True)
        (r / "arch/arm64/configs/rodin_defconfig").write_text(defconfig)
        (r / "arch/arm64/configs/seed-off.config").write_text(seed)
        (r / "arch/arm64/configs/rodin-73-pwm.config").write_text(fragment)
        (dts / "mt6899-sensors.dtsi").write_text(sensors)
        (dts / "mt6899-rodin.dts").write_text(board)
        p = subprocess.run([sys.executable, str(CHECKER), "--root", td],
                           capture_output=True, text=True, timeout=30)
        return p.returncode, p.stdout + p.stderr


class PwmDisabled(unittest.TestCase):
    def test_pass(self):
        rc, out = run()
        self.assertEqual(rc, 0, out)

    def test_residual_1796_reprova(self):
        bad = DEFCONFIG.replace("# CONFIG_PWM_MEDIATEK is not set",
                                "CONFIG_PWM_MEDIATEK=m").replace(
            "# CONFIG_BACKLIGHT_QCOM_WLED is not set",
            "CONFIG_BACKLIGHT_QCOM_WLED=m").replace(
            "# CONFIG_BACKLIGHT_LP855X is not set",
            "CONFIG_BACKLIGHT_LP855X=m")
        rc, out = run(defconfig=bad)
        self.assertEqual(rc, 1)
        self.assertIn("PWM_MEDIATEK", out)

    def test_simbolo_novo_fora_allowlist(self):
        rc, _ = run(defconfig=DEFCONFIG + "CONFIG_PWM_FUTURO=m\n")
        self.assertEqual(rc, 1)

    def test_duplicado_last_wins(self):
        rc, _ = run(defconfig=DEFCONFIG + "CONFIG_PWM_MEDIATEK=m\n")
        self.assertEqual(rc, 1)

    def test_core_removido(self):
        rc, _ = run(defconfig=DEFCONFIG.replace("CONFIG_PWM=y\n", ""))
        self.assertEqual(rc, 1)

    def test_pwms_consumidor(self):
        rc, _ = run(board=BOARD + '/ { bl { pwms = <&irtx_pwm 0>; }; };\n')
        self.assertEqual(rc, 1)

    def test_backlight_node(self):
        rc, _ = run(sensors=SENSORS + '/ { backlight { compatible = '
                    '"pwm-backlight"; status = "disabled"; }; };\n')
        self.assertEqual(rc, 1)

    def test_irtx_okay(self):
        rc, _ = run(board='&irtx_pwm {\n\tstatus = "okay";\n};\n')
        self.assertEqual(rc, 1)

    def test_irtx_segundo_bloco(self):
        rc, _ = run(board=BOARD + BOARD)
        self.assertEqual(rc, 1)

    def test_delete_property(self):
        rc, _ = run(board=BOARD + "/delete-property/ &irtx_pwm;\n")
        self.assertEqual(rc, 1)

    def test_provedor_mt6899_sem_status(self):
        # Sem status = enabled por default OF; #pwm-cells = provedor.
        rc, _ = run(board=BOARD + '/ { soc { pwm0: pwm-controller@11007000'
                    ' { compatible = "mediatek,mt6899-pwm";'
                    ' #pwm-cells = <3>; }; }; };\n')
        self.assertEqual(rc, 1)

    def test_provedor_segunda_string_compatible(self):
        # Fallback na 2a string, sem #pwm-cells: a regex antiga so
        # olhava a 1a string e o provedor enabled passava (rc=0).
        rc, out = run(board=BOARD + '/ { soc { disp@11007000'
                      ' { compatible = "vendor,disp",'
                      ' "mediatek,mt6899-pwm";'
                      ' clocks = <&x 1>; status = "okay"; }; }; };\n')
        self.assertEqual(rc, 1)
        self.assertIn("mediatek,mt6899-pwm", out)

    def test_backlight_segunda_string_compatible(self):
        rc, _ = run(board=BOARD + '/ { bl { compatible = "vendor,bl",'
                    ' "pwm-backlight"; status = "okay"; }; };\n')
        self.assertEqual(rc, 1)

    def test_irtx_props_extras(self):
        rc, _ = run(sensors=SENSORS.replace(
            'status = "disabled";',
            'clocks = <&x 1>; pwm-supply = <&y>; status = "disabled";'))
        self.assertEqual(rc, 1)

    def test_irtx_status_duplicado_okay_por_ultimo(self):
        rc, _ = run(sensors=SENSORS.replace(
            'status = "disabled";',
            'status = "disabled"; status = "okay";'))
        self.assertEqual(rc, 1)

    def test_irtx_sem_data_invert(self):
        rc, _ = run(sensors=SENSORS.replace(
            "\t\tpwm-data-invert = <0>;\n", ""))
        self.assertEqual(rc, 1)

    def test_seed_flip(self):
        rc, out = run(seed=DEFCONFIG.replace(
            "# CONFIG_PWM_MEDIATEK is not set", "CONFIG_PWM_MEDIATEK=y"))
        self.assertEqual(rc, 1)
        self.assertIn("seed-off", out)

    def test_fragmento_flip(self):
        rc, _ = run(fragment="CONFIG_PWM_MTK_DISP=y\n")
        self.assertEqual(rc, 1)

    def test_comentario_nao_esconde_okay(self):
        rc, _ = run(board='&irtx_pwm { /* x */ status = "okay"; };\n')
        self.assertEqual(rc, 1)


if __name__ == "__main__":
    unittest.main()
