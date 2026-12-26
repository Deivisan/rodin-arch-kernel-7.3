"""Thermal estrangeiro/generico fail-closed, rodin MT6899 7.3.

NAO-FLASHABLE, HW=0. THERMAL_MMIO/PCIE_THERMAL/THERMAL_CORE_TESTING/
THERMAL_DEBUGFS nao tem gate ARCH_*/COMPILE_TEST no Kconfig pinado
7.3.11 e as deps ja estao satisfeitas (THERMAL/PCIEPORTBUS/DEBUG_FS
=y, OF/HAS_IOMEM arm64): sem pin exato, =y/=m ou select/default
passava no mini-build (que so confere simbolo presente). Pin exato
ancorado (comentario nao conta) no defconfig + espelho no fragmento
cpufreq-cooling + guarda executada no mini-build.sh.
"""
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
SYMS = ("THERMAL_MMIO", "PCIE_THERMAL", "THERMAL_CORE_TESTING",
        "THERMAL_DEBUGFS")


def pins_ok(text):
    lines = text.splitlines()
    for sym in SYMS:
        if lines.count(f"# CONFIG_{sym} is not set") != 1:
            return False
        if re.search(rf"^CONFIG_{sym}=[ym]$", text, re.M):
            return False
    return True


class TestThermalExt(unittest.TestCase):
    def test_pins_exatos_defconfig_e_fragmento(self):
        for rel in ("arch/arm64/configs/rodin_defconfig",
                    "arch/arm64/configs/rodin-73-cpufreq-cooling.config"):
            self.assertTrue(pins_ok((ROOT / rel).read_text()), rel)

    def test_guarda_no_caminho_executado(self):
        mini = (ROOT / "scripts/ci/mini-build.sh").read_text()
        for sym in SYMS:
            self.assertIn(sym, mini)
        self.assertIn('grep -qxE "$sym=[ym]" "$OUT/.config"', mini)

    def test_negativos(self):
        good = "\n".join(f"# CONFIG_{s} is not set" for s in SYMS)
        self.assertTrue(pins_ok(good))
        for sym in SYMS:  # pin apagado
            self.assertFalse(pins_ok("\n".join(
                ln for ln in good.splitlines()
                if ln != f"# CONFIG_{sym} is not set")))
            # pin falso em comentario / substring
            self.assertFalse(pins_ok(good.replace(
                f"# CONFIG_{sym} is not set",
                f"# nota: CONFIG_{sym} is not set um dia")))
            # ligado apesar do pin
            self.assertFalse(pins_ok(good + f"\nCONFIG_{sym}=y"))
            self.assertFalse(pins_ok(good + f"\nCONFIG_{sym}=m"))


if __name__ == "__main__":
    unittest.main()
