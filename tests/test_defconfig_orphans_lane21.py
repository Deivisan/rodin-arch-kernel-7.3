"""Lane21: defconfig orfaos KEYBOARD_ADC/MTK_LVTS_THERMAL/NVMEM.

NAO-FLASHABLE, HW=0. Orfao = filho =y/=m com pai off/ausente, que o
olddefconfig descartaria em silencio. Fix fail-closed, sem religar
perigoso: KEYBOARD_ADC off (IIO off lane12, sem no adc-keys), filhos
NVMEM off + pai NVMEM off explicito (SL28 estrangeiro, RMEM expoe
reserved-memory, EEPROM sem no; MTK_EFUSE ja off), e pai THERMAL=y
explicito/passivo; MTK_LVTS_THERMAL off explicito (vive sob
`if MTK_THERMAL`, que segue off -- mini-build provou o descarte;
sem match mt6899, no disabled) -- cooling/emulacao off e
THERMAL_EMERGENCY_POWEROFF_DELAY_MS sai (default 0 = sem poweroff).
"""
import pathlib
import re
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
CFG = ROOT / "arch/arm64/configs"
CHECKER = ROOT / "scripts/check-rodin-defconfig-power.py"

OFF = ("KEYBOARD_ADC", "IIO", "NVMEM", "NVMEM_LAYOUT_SL28_VPD",
       "NVMEM_RMEM", "EEPROM_AT24", "EEPROM_AT25", "NVMEM_MTK_EFUSE",
       "CPU_THERMAL", "CPU_IDLE_THERMAL", "DEVFREQ_THERMAL",
       "THERMAL_EMULATION", "THERMAL_GOV_USER_SPACE",
       "THERMAL_GOV_BANG_BANG", "THERMAL_GOV_POWER_ALLOCATOR",
       "MTK_THERMAL", "MTK_LVTS_THERMAL", "GENERIC_ADC_THERMAL")


def parse(text):
    cfg = {}
    for line in text.splitlines():
        m = re.match(r"CONFIG_([A-Z0-9_]+)=(.+)$", line) or \
            re.match(r"# CONFIG_([A-Z0-9_]+) is not set$", line)
        if m:
            cfg[m.group(1)] = m.group(2) if "=" in line else "n"
    return cfg


def run_checker(text):
    with tempfile.TemporaryDirectory() as td:
        dc = pathlib.Path(td) / "rodin_defconfig"
        dc.write_text(text)
        r = subprocess.run([sys.executable, str(CHECKER), str(dc)],
                           capture_output=True, text=True, timeout=30)
        return r.returncode, r.stdout + r.stderr


class TestOrphansLane21(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.defc_text = (CFG / "rodin_defconfig").read_text()
        cls.defc = parse(cls.defc_text)
        cls.seed = parse((CFG / "seed-off.config").read_text())

    def test_pais_e_filhos_explicitos(self):
        self.assertEqual(self.defc.get("THERMAL"), "y")
        self.assertEqual(self.defc.get("MTK_LVTS_THERMAL"), "n")
        self.assertEqual(self.defc.get("THERMAL_NETLINK"), "y")
        for sym in OFF:
            with self.subTest(sym=sym):
                self.assertEqual(self.defc.get(sym), "n")
        self.assertNotIn("THERMAL_EMERGENCY_POWEROFF_DELAY_MS",
                         self.defc)

    def test_seed_espelho_exato(self):
        self.assertEqual(self.defc, self.seed)

    def test_fragmento_cpufreq_cooling_concorda(self):
        frag = parse((CFG / "rodin-73-cpufreq-cooling.config")
                     .read_text())
        for sym in ("THERMAL", "MTK_LVTS_THERMAL", "THERMAL_NETLINK"):
            self.assertEqual(frag.get(sym), self.defc.get(sym), sym)

    def test_checker_passa_no_defconfig(self):
        rc, out = run_checker(self.defc_text)
        self.assertEqual(rc, 0, out)

    def test_ressurreicao_orfa_reprova(self):
        muts = [
            ("# CONFIG_KEYBOARD_ADC is not set",
             "CONFIG_KEYBOARD_ADC=m"),
            ("# CONFIG_IIO is not set", "CONFIG_IIO=y"),
            ("CONFIG_THERMAL=y", "# CONFIG_THERMAL is not set"),
            ("CONFIG_THERMAL=y\n", ""),
            ("# CONFIG_NVMEM is not set", "CONFIG_NVMEM=y"),
            ("# CONFIG_NVMEM_RMEM is not set", "CONFIG_NVMEM_RMEM=m"),
            ("# CONFIG_NVMEM_LAYOUT_SL28_VPD is not set",
             "CONFIG_NVMEM_LAYOUT_SL28_VPD=m"),
            ("# CONFIG_EEPROM_AT24 is not set", "CONFIG_EEPROM_AT24=m"),
            ("# CONFIG_MTK_LVTS_THERMAL is not set",
             "CONFIG_MTK_LVTS_THERMAL=m"),
            ("# CONFIG_CPU_THERMAL is not set", "CONFIG_CPU_THERMAL=y"),
        ]
        for old, new in muts:
            with self.subTest(old=old):
                self.assertIn(old, self.defc_text)
                rc, out = run_checker(
                    self.defc_text.replace(old, new, 1))
                self.assertEqual(rc, 1, out)


if __name__ == "__main__":
    unittest.main()
