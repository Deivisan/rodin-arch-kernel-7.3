"""Lane1910: residual foreign POWER_RESET_* off (NAO-FLASHABLE, HW=0).

Post-1889 residual: every drivers/power/reset/Kconfig child in the
pinned 7.3.11 tree (5e357b17) not already pinned -- 33 foreign/
generic children (MSM/HISI/LTC2952/AS3722/AT91/.../QEMU_VIRT_CTRL)
plus POWER_MLXBF -- is pinned off in the 3 mirrors and in HARD_OFF.
The 5 pre-1889 pins (GPIO/GPIO_RESTART/XGENE/SYSCON/
SYSCON_POWEROFF) join HARD_OFF too, so removing any pin fails.
Parent POWER_RESET is deliberately NOT pinned: ARCH_ARM64 selects
it unconditionally (arch/arm64/Kconfig:249; olddefconfig on the PC
resolved =y despite an off pin), so pinning it off would be bogus
and fail the mini-build pin guard. REBOOT_MODE is promptless/
selected-only; selectors SYSCON_/NVMEM_REBOOT_MODE already HARD_OFF.
Checker wiring into mini-build came with lane1889.
"""
import importlib.util
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
CFG = ROOT / "arch/arm64/configs"
MIRRORS = ("rodin_defconfig", "seed-off.config",
           "rodin-73-power-failclosed.config")
# New mirror pins, Kconfig order (7.3.11 drivers/power/reset/Kconfig).
NEW = """POWER_RESET_AS3722 POWER_RESET_AT91_POWEROFF
POWER_RESET_AT91_RESET POWER_RESET_AT91_SAMA5D2_SHDWC
POWER_RESET_ATC260X POWER_RESET_AXXIA POWER_RESET_BRCMKONA
POWER_RESET_BRCMSTB POWER_RESET_EP93XX POWER_RESET_GEMINI_POWEROFF
POWER_RESET_HISI POWER_RESET_LINKSTATION POWER_RESET_MCF_RCM
POWER_RESET_MACSMC POWER_RESET_MSM POWER_RESET_OCELOT_RESET
POWER_RESET_ODROID_GO_ULTRA_POWEROFF POWER_RESET_PIIX4_POWEROFF
POWER_RESET_LTC2952 POWER_RESET_QNAP POWER_RESET_REGULATOR
POWER_RESET_RESTART POWER_RESET_ST POWER_RESET_TH1520_AON
POWER_RESET_TORADEX_EC POWER_RESET_TPS65086 POWER_RESET_VERSATILE
POWER_RESET_VEXPRESS POWER_RESET_KEYSTONE POWER_RESET_SPACEMIT_P1
POWER_RESET_RMOBILE POWER_RESET_SC27XX POWER_MLXBF
POWER_RESET_QEMU_VIRT_CTRL""".split()
OLD5 = """POWER_RESET_GPIO POWER_RESET_GPIO_RESTART POWER_RESET_XGENE
POWER_RESET_SYSCON POWER_RESET_SYSCON_POWEROFF""".split()
LANE1889 = ("POWER_RESET_QCOM_PON", "POWER_RESET_MT6323")
# Completeness: all 40 POWER_RESET_* children of 7.3.11 + MLXBF.
ALL = NEW + OLD5 + list(LANE1889)

_spec = importlib.util.spec_from_file_location(
    "powerchk", ROOT / "scripts/check-rodin-defconfig-power.py")
CHK = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(CHK)
TEXTS = {name: (CFG / name).read_text() for name in MIRRORS}


def anchored(text, sym):
    return len(re.findall(rf"^# CONFIG_{sym} is not set$",
                          text, re.M))


def errors_for(text):
    errs = []
    cfg = CHK.parse(text, "mutant", errs)
    CHK.check_cfg(cfg, "mutant", errs, require_explicit_off=True)
    return errs


class PowerResetExt(unittest.TestCase):
    def test_counts(self):
        self.assertEqual((len(NEW), len(ALL)), (34, 41))

    def test_pins_anchored_once_each_mirror(self):
        for name, text in TEXTS.items():
            for sym in ALL:
                self.assertEqual(anchored(text, sym), 1, (name, sym))
                self.assertNotRegex(text, rf"^CONFIG_{sym}=[ym]$",
                                    (name, sym))

    def test_parent_not_pinned_arm64_selects_it(self):
        for name, text in TEXTS.items():
            self.assertEqual(anchored(text, "POWER_RESET"), 0, name)
        self.assertNotIn("POWER_RESET", CHK.HARD_OFF)

    def test_all_in_hard_off(self):
        for sym in ALL:
            self.assertIn(sym, CHK.HARD_OFF, sym)
        self.assertIn("SYSCON_REBOOT_MODE", CHK.HARD_OFF)
        self.assertIn("NVMEM_REBOOT_MODE", CHK.HARD_OFF)

    def test_checker_wired_by_1889(self):
        mini = (ROOT / "scripts/ci/mini-build.sh").read_text()
        self.assertIn("check-rodin-defconfig-power.py", mini)

    def test_positive_defconfig_passes(self):
        self.assertEqual(errors_for(TEXTS["rodin_defconfig"]), [])

    def test_mutants_fail_closed(self):
        base = TEXTS["rodin_defconfig"]
        for sym in NEW + OLD5:
            pin = f"# CONFIG_{sym} is not set\n"
            self.assertIn(pin, base, sym)
            mutants = {
                "removed": base.replace(pin, ""),
                "y": base.replace(pin, f"CONFIG_{sym}=y\n"),
                "m": base.replace(pin, f"CONFIG_{sym}=m\n"),
                # Fake pin inside a comment must not satisfy HARD_OFF.
                "comment": base.replace(pin, f"# x CONFIG_{sym} off\n"),
                "duplicate": base.replace(pin, pin + pin),
            }
            for kind, text in mutants.items():
                self.assertTrue(errors_for(text), (sym, kind))


if __name__ == "__main__":
    unittest.main()
