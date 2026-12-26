"""Power-supply estrangeiro fail-closed (rodin 7.3, NAO-FLASHABLE).

HW=0: so o par read-only BQ27XXX (=m+=m) e o esqueleto
MFD_MT6375_RODIN (=m) podem estar ligados. Gauge/charger/
power-supply estrangeiro no defconfig ou em fragmento reprova, e
o mini-build tem de chamar o checker (checker orfao nao guarda).
"""
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
CHECKER = ROOT / "scripts/check-rodin-defconfig-power.py"
CONFIGS = ROOT / "arch/arm64/configs"


def run_checker(defconfig, frag_dir):
    return subprocess.run(
        [sys.executable, str(CHECKER), str(defconfig),
         "--fragments", str(frag_dir)],
        capture_output=True, text=True, timeout=60)


class TestPowerSupplyForeign(unittest.TestCase):
    def test_base_passa_e_mini_build_chama_checker(self):
        r = run_checker(CONFIGS / "rodin_defconfig", CONFIGS)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        mini = (ROOT / "scripts/ci/mini-build.sh").read_text()
        self.assertIn("check-rodin-defconfig-power.py", mini)
        self.assertIn("--fragments", mini)

    def mutated(self, where, line):
        tmp = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, True)
        frags = tmp / "configs"
        shutil.copytree(CONFIGS, frags)
        target = frags / where
        target.write_text(target.read_text() + line + "\n")
        return run_checker(frags / "rodin_defconfig", frags)

    def test_gauge_estrangeiro_defconfig_falha(self):
        for line in ("CONFIG_BATTERY_CW2015=y",
                     "CONFIG_BATTERY_MAX17040=m",
                     "CONFIG_POWER_SUPPLY_HWMON=y",
                     "CONFIG_CHARGER_BQ256XX=y",
                     "CONFIG_MFD_MT6375_RODIN=y"):
            with self.subTest(line=line):
                r = self.mutated("rodin_defconfig", line)
                self.assertNotEqual(r.returncode, 0,
                                    r.stdout + r.stderr)
                self.assertIn(line.split("=")[0],
                              r.stdout + r.stderr)

    def test_gauge_estrangeiro_fragmento_falha(self):
        r = self.mutated("rodin-73-charger-battery.config",
                         "CONFIG_BATTERY_MAX17040=m")
        self.assertNotEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("BATTERY_MAX17040", r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
