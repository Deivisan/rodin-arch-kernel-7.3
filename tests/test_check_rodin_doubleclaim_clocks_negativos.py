#!/usr/bin/env python3
"""Negativos CLI de check-rodin-doubleclaim-clocks.py (orfaos/CI).

Checker era orfao (baseline) e defasado: esperava 1 hardware-voter,
o DTS tem 2 (topckgen+apmixedsys, ambos disabled). Positivo na
arvore real + fixture copiada; mutantes exigem rc=1 e a linha FAIL.
NAO-FLASHABLE, HW=0; flip so na copia tmp.
"""
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
CHECKER = ROOT / "scripts/check-rodin-doubleclaim-clocks.py"
DTS = "arch/arm64/boot/dts/mediatek"
FILES = [
    f"{DTS}/mt6899-gpio-eint.dtsi", f"{DTS}/mt6899-clocks.dtsi",
    f"{DTS}/mt6899-hw-ccf-voter.dtsi", f"{DTS}/mt6899.dtsi",
    f"{DTS}/mt6899-rodin.dts", f"{DTS}/mt6899-connsys.dtsi",
    "drivers/clk/mediatek/clk-mt6899.c",
    "drivers/clk/mediatek/clk-mt6899-apmixedsys.c",
    "drivers/pinctrl/mediatek/pinctrl-mt6899.c",
]


def run(root):
    return subprocess.run(
        [sys.executable, "-B", str(CHECKER), str(root)],
        capture_output=True, text=True, timeout=60)


class DoubleclaimNegativos(unittest.TestCase):
    def fixture(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = pathlib.Path(tmp.name)
        for rel in FILES:
            dst = root / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / rel, dst)
        # scan hits: todos os .c dos dois dirs (poucos, pequenos)
        for d in ("drivers/clk/mediatek", "drivers/pinctrl/mediatek"):
            for src in (ROOT / d).glob("*.c"):
                shutil.copyfile(src, root / d / src.name)
        return root

    def mutante(self, rel, old, new, fail_frag, count=1):
        root = self.fixture()
        p = root / rel
        txt = p.read_text()
        self.assertIn(old, txt, f"ancora ausente em {rel}: {old!r}")
        p.write_text(txt.replace(old, new, count))
        r = run(root)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("FAIL " + fail_frag, r.stdout)

    def test_positivo_arvore_real(self):
        r = run(ROOT)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("RESULT PASS", r.stdout)

    def test_positivo_fixture(self):
        r = run(self.fixture())
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_gpio_flip_okay(self):
        self.mutante(f"{DTS}/mt6899-gpio-eint.dtsi",
                     'compatible = "mediatek,gpio";\n\t\treg = <0 0x10005000 0 0x1000>;\n\t\tstatus = "disabled";',
                     'compatible = "mediatek,gpio";\n\t\treg = <0 0x10005000 0 0x1000>;\n\t\tstatus = "okay";',
                     "gpio@10005000")

    def test_voter_alvo_trocado(self):
        self.mutante(f"{DTS}/mt6899-clocks.dtsi",
                     "mediatek,hardware-voter = <&hw_ccf>;",
                     "mediatek,hardware-voter = <&mm_hw_ccf>;",
                     "hardware-voter")

    def test_voter_removido(self):
        self.mutante(f"{DTS}/mt6899-clocks.dtsi",
                     "\t\t\tmediatek,hardware-voter = <&hw_ccf>;\n", "",
                     "hardware-voter")

    def test_voter_extra(self):
        self.mutante(f"{DTS}/mt6899-clocks.dtsi",
                     "mediatek,hardware-voter = <&hw_ccf>;",
                     "mediatek,hardware-voter = <&hw_ccf>;\n\t\t\tmediatek,hardware-voter = <&hw_ccf>;",
                     "hardware-voter")

    def test_assigned_clock_rates(self):
        self.mutante(f"{DTS}/mt6899-clocks.dtsi",
                     'compatible = "mediatek,mt6899-topckgen";',
                     'compatible = "mediatek,mt6899-topckgen";\n\t\t\tassigned-clock-rates = <26000000>;',
                     "no assigned-clock-rates")

    def test_rodin_pio_sem_redisable(self):
        self.mutante(f"{DTS}/mt6899-rodin.dts",
                     '&pio {\n\tstatus = "disabled";\n};',
                     '&pio {\n\tstatus = "okay";\n};',
                     "rodin re-disables &pio")

    def test_pinctrl_ioremap(self):
        self.mutante("drivers/pinctrl/mediatek/pinctrl-mt6899.c",
                     "return -ENODEV;",
                     "ioremap(0x10005000, 0x1000);\n\treturn -ENODEV;",
                     "pinctrl probe")

    def test_parents_registered_true(self):
        self.mutante("drivers/clk/mediatek/clk-mt6899.c",
                     "mt6899_top_parents_registered(void)\n{\n\treturn false;",
                     "mt6899_top_parents_registered(void)\n{\n\treturn true;",
                     "topckgen parents_registered() hardcoded false")


if __name__ == "__main__":
    unittest.main()
