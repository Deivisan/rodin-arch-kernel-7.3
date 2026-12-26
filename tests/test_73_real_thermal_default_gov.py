"""Thermal default-governor fail-closed, rodin MT6899 7.3.

NAO-FLASHABLE, HW=0. A choice THERMAL_DEFAULT_GOV_* (Kconfig pinado
7.3.11) faz select do governor: FAIR_SHARE/USER_SPACE nao tem
depends. THERMAL_GOV_FAIR_SHARE so tinha pin no fragmento
cpufreq-cooling e no checker orfao check-rodin-cpufreq-cooling.py
(nao chamado por mini-build.sh/mini-build.yml), sem espelho no
rodin_defconfig: CONFIG_THERMAL_DEFAULT_GOV_FAIR_SHARE=y ligava
fair_share via select sem violar pin nenhum no caminho executado.
Default travado em step_wise + pin exato dos outros 4 membros da
choice no defconfig, espelho no fragmento e guarda pre-build no
mini-build.sh (pin apagado = FAIL antes do fetch; select que ligar
apesar do pin reprova no loop generico pos-defconfig).
"""
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
OFF = ("THERMAL_DEFAULT_GOV_FAIR_SHARE",
       "THERMAL_DEFAULT_GOV_USER_SPACE",
       "THERMAL_DEFAULT_GOV_POWER_ALLOCATOR",
       "THERMAL_DEFAULT_GOV_BANG_BANG")
ON = "THERMAL_DEFAULT_GOV_STEP_WISE"


def pins_ok(text):
    lines = text.splitlines()
    if lines.count(f"CONFIG_{ON}=y") != 1:
        return False
    for sym in OFF:
        if lines.count(f"# CONFIG_{sym} is not set") != 1:
            return False
        if re.search(rf"^CONFIG_{sym}=[ym]$", text, re.M):
            return False
    return True


class TestThermalDefaultGov(unittest.TestCase):
    def test_pins_exatos_defconfig_e_fragmento(self):
        for rel in ("arch/arm64/configs/rodin_defconfig",
                    "arch/arm64/configs/rodin-73-cpufreq-cooling.config"):
            self.assertTrue(pins_ok((ROOT / rel).read_text()), rel)

    def test_guarda_no_caminho_executado(self):
        mini = (ROOT / "scripts/ci/mini-build.sh").read_text()
        for sym in (ON,) + OFF:
            self.assertIn(sym, mini)
        self.assertIn('grep -qxF "$sym" "$DEFCONFIG"', mini)
        self.assertIn("pin thermal ausente", mini)

    def test_negativos(self):
        good = "\n".join([f"CONFIG_{ON}=y"]
                         + [f"# CONFIG_{s} is not set" for s in OFF])
        self.assertTrue(pins_ok(good))
        # default step_wise apagado / rebaixado
        self.assertFalse(pins_ok(good.replace(f"CONFIG_{ON}=y\n", "")))
        self.assertFalse(pins_ok(good.replace(f"CONFIG_{ON}=y",
                                              f"CONFIG_{ON}=m")))
        for sym in OFF:
            # pin apagado (a mutacao que abria o furo)
            self.assertFalse(pins_ok("\n".join(
                ln for ln in good.splitlines()
                if ln != f"# CONFIG_{sym} is not set")))
            # pin falso em comentario / substring
            self.assertFalse(pins_ok(good.replace(
                f"# CONFIG_{sym} is not set",
                f"# nota: CONFIG_{sym} is not set um dia")))
            # ligado apesar do pin (select da choice)
            self.assertFalse(pins_ok(good + f"\nCONFIG_{sym}=y"))
            self.assertFalse(pins_ok(good + f"\nCONFIG_{sym}=m"))


if __name__ == "__main__":
    unittest.main()
