"""RED/GREEN bateria/ET7480: checker verde na arvore, mutantes mortos."""
import pathlib
import shutil
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
CHECKER = ROOT / "scripts/check-rodin-bateria-et7480.py"
FILES = [
    "drivers/power/supply/rodin-battery-gate.h",
    "drivers/power/supply/rodin-battery-diag.c",
    "drivers/power/supply/Kconfig.rodin-battery-diag",
    "drivers/power/supply/Makefile.rodin-battery-diag",
    "docs/power/rodin-bateria-et7480-fuelgauge.md",
    "arch/arm64/boot/dts/mediatek/mt6899-charger-battery.dtsi",
]
GATE, DRV = FILES[0], FILES[1]
# (arquivo, de, para) -- cada mutante tem que matar o checker.
MUTANTS = [
    (DRV, ".et7480_present = 0", ".et7480_present = 1"),
    (DRV, ".fuel_gauge_psy_present = 0", ".fuel_gauge_psy_present = 1"),
    (DRV, ".limits_validated = 0", ".limits_validated = 1"),
    (DRV, "rodin_battery_gate(&in)", "0 /* gate removido */"),
    (GATE, "return -RODIN_BAT_EPERM;\n}\n\nstatic inline int "
           "rodin_battery_write_charge_voltage_uv",
     "return 0;\n}\n\nstatic inline int "
     "rodin_battery_write_charge_voltage_uv"),
    (GATE, "RODIN_BAT_SOC_MAX_PCT 100", "RODIN_BAT_SOC_MAX_PCT 255"),
    (DRV, '.compatible = "mediatek,mt6375-gauge"',
     '.compatible = "et7480,charger"'),
    (DRV, "return -EOPNOTSUPP;",
     "power_supply_register(NULL, NULL);\n\treturn -EOPNOTSUPP;"),
]


def run_checker(root):
    return subprocess.run([sys.executable, str(CHECKER), str(root)],
                          capture_output=True, text=True).returncode


def test_green():
    assert run_checker(ROOT) == 0


def test_mutantes_mortos():
    assert len(MUTANTS) >= 6
    for rel, old, new in MUTANTS:
        with tempfile.TemporaryDirectory() as td:
            base = pathlib.Path(td)
            for f in FILES:
                dst = base / f
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy(ROOT / f, dst)
            p = base / rel
            txt = p.read_text()
            assert old in txt, (rel, old)
            p.write_text(txt.replace(old, new, 1))
            assert run_checker(base) != 0, f"mutante vivo: {rel} {old!r}"


import unittest


class BateriaEt7480(unittest.TestCase):
    def test_green_e_mutantes(self):
        test_green()
        test_mutantes_mortos()


if __name__ == "__main__":
    test_green()
    test_mutantes_mortos()
    print(f"PASS bateria-et7480 GREEN + {len(MUTANTS)} mutantes mortos")
