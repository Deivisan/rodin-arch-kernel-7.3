"""Testes fail-closed do checker power/thermal/charger (HW=0)."""
import pathlib
import subprocess
import sys
import tempfile
import unittest

HERE = pathlib.Path(__file__).resolve().parent
CHK = HERE / "check_power_config.py"
FRAG = HERE / "rodin-73-power-thermal.config"
DEF = HERE.parents[2] / "arch/arm64/configs/rodin_defconfig"


def run(*args):
    return subprocess.run([sys.executable, "-B", str(CHK), *args],
                          capture_output=True, text=True, timeout=55)


class TestPowerConfig(unittest.TestCase):
    def test_efetivo_corrigido_pass(self):
        r = run()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("PASS", r.stdout)

    def test_audit_acha_criticos(self):
        r = run("--audit")
        self.assertEqual(r.returncode, 0, r.stderr)
        for s in ("FALTANTE defconfig sem REGULATOR", "HWMON=n"):
            self.assertIn(s, r.stdout)

    def _mutant(self, transform):
        with tempfile.TemporaryDirectory() as td:
            p = pathlib.Path(td) / "frag.config"
            p.write_text(transform(FRAG.read_text()))
            return run("--fragment", str(p))

    def test_bq25980_y_falha(self):
        r = self._mutant(lambda t: t.replace(
            "# CONFIG_CHARGER_BQ25980 is not set",
            "CONFIG_CHARGER_BQ25980=y"))
        self.assertEqual(r.returncode, 1)
        self.assertIn("FORBIDDEN CHARGER_BQ25980", r.stderr)

    def test_gauge_y_falha(self):
        r = self._mutant(lambda t: t.replace(
            "CONFIG_BATTERY_BQ27XXX=m", "CONFIG_BATTERY_BQ27XXX=y"))
        self.assertEqual(r.returncode, 1)

    def test_remover_required_falha(self):
        r = self._mutant(lambda t: t.replace(
            "CONFIG_POWER_SUPPLY=y\n", ""))
        self.assertEqual(r.returncode, 1)
        self.assertIn("POWER_SUPPLY", r.stderr)

    def test_duplicado_e_malformado_fail_closed(self):
        r = self._mutant(lambda t: t + "CONFIG_PM=y\n")
        self.assertEqual(r.returncode, 2)
        r = self._mutant(lambda t: t + "CONFIG_PM =\n")
        self.assertEqual(r.returncode, 2)

    def test_arquivo_ausente_fail_closed(self):
        r = run("--defconfig", "/nonexistent/rodin_defconfig")
        self.assertEqual(r.returncode, 2)
        self.assertIn("FAIL-CLOSED", r.stderr)

    def test_dts_okay_falha(self):
        src = (HERE.parents[2] / "arch/arm64/boot/dts/mediatek"
               "/mt6899-charger-battery.dtsi").read_text()
        with tempfile.TemporaryDirectory() as td:
            p = pathlib.Path(td) / "c.dtsi"
            p.write_text(src.replace('status = "disabled"',
                                     'status = "okay"', 1))
            r = run("--dts-charger", str(p))
        self.assertEqual(r.returncode, 1)
        self.assertIn("fail-open", r.stderr)

    def test_outro_fragmento_forbidden_falha(self):
        # Mutante fail-open: fragmento alheio liga forbidden.
        with tempfile.TemporaryDirectory() as td:
            td = pathlib.Path(td)
            (td / "rodin_defconfig").write_text(
                "# CONFIG_CHARGER_BQ25980 is not set\n")
            (td / "rodin-73-usb.config").write_text(
                "CONFIG_CHARGER_BQ25980=y\n")
            r = run("--defconfig", str(td / "rodin_defconfig"))
        self.assertEqual(r.returncode, 1)
        self.assertIn("rodin-73-usb.config", r.stderr)

    def test_fragmento_sem_atuacao(self):
        text = FRAG.read_text()
        self.assertIn("NAO-FLASHABLE", text)
        for bad in ("CONFIG_CHARGER_BQ25980=y",
                    "CONFIG_CHARGER_BQ25980=m",
                    "CONFIG_BATTERY_BQ27XXX=y",
                    "CONFIG_THERMAL_EMULATION=y"):
            self.assertNotIn(bad, text)


if __name__ == "__main__":
    unittest.main()
