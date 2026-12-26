#!/usr/bin/env python3
# Lane1781: regulators MT6363/MT6368/MT6375 fail-closed (NAO-FLASHABLE).
# Furo: checkers existiam mas mini-build/workflow nao chamavam nenhum;
# MFD_MT6375_RODIN sem pin no defconfig; mt6363/mt6375 sem override
# disabled na placa. Este teste roda no CI (test_73_real_*.py).
import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
CHECKERS = (
    "check-rodin-mt6363-disabled.py",
    "check-rodin-mt6363-rail-consumers.py",
    "check-rodin-mt6368-rail-consumers.py",
    "check-rodin-power-failclosed.py",
    "check-rodin-defconfig-power.py",
    "check-rodin-dts-orphans.py",
)


def run(*args):
    return subprocess.run(
        [sys.executable, *args], cwd=ROOT,
        capture_output=True, text=True, timeout=30)


class RegulatorsL1781(unittest.TestCase):
    def test_mini_build_chama_checkers(self):
        sh = (ROOT / "scripts/ci/mini-build.sh").read_text()
        for checker in CHECKERS:
            self.assertIn(checker, sh, f"mini-build nao chama {checker}")
            self.assertTrue((ROOT / "scripts" / checker).is_file())

    def test_checkers_passam_na_main(self):
        for checker in CHECKERS:
            r = run(f"scripts/{checker}")
            self.assertEqual(r.returncode, 0, f"{checker}: {r.stdout}{r.stderr}")

    def test_pin_mt6375_e_override_placa(self):
        defconfig = (ROOT / "arch/arm64/configs/rodin_defconfig").read_text()
        self.assertIn("CONFIG_MFD_MT6375_RODIN=m\n", defconfig)
        self.assertNotRegex(defconfig, r"CONFIG_(?:REGULATOR_\w+|MFD_(?!MT6375_RODIN=m\b)\w+)=[ym]")
        rodin = (ROOT / "arch/arm64/boot/dts/mediatek/"
                 "mt6899-rodin.dts").read_text()
        for label in ("mt6363", "mt6375", "mt6368", "spmi"):
            self.assertIn(f'&{label} {{\n\tstatus = "disabled";\n}};', rodin)

    def test_negativo_defconfig_mt6375_ligado_ou_sem_pin(self):
        defconfig = (ROOT / "arch/arm64/configs/rodin_defconfig").read_text()
        for mut in (
            defconfig.replace("CONFIG_MFD_MT6375_RODIN=m",
                              "CONFIG_MFD_MT6375_RODIN=y"),
            defconfig.replace("CONFIG_MFD_MT6375_RODIN=m\n", ""),
            defconfig + "CONFIG_REGULATOR_MT6360=y\n",
        ):
            with tempfile.NamedTemporaryFile(
                    "w", suffix="_defconfig", delete=False) as f:
                f.write(mut)
                name = f.name
            r = run("scripts/check-rodin-defconfig-power.py", name)
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)

    def test_negativo_mt6363_always_on(self):
        frag = (ROOT / "arch/arm64/boot/dts/mediatek/"
                "mt6899-mt6363.dtsi").read_text()
        mut = frag.replace('regulator-name = "mt6363_vemc";',
                           'regulator-name = "mt6363_vemc";\n'
                           '\t\t\t\tregulator-always-on;', 1)
        self.assertNotEqual(mut, frag)
        with tempfile.NamedTemporaryFile(
                "w", suffix=".dtsi", delete=False) as f:
            f.write(mut)
            name = f.name
        r = run("scripts/check-rodin-mt6363-disabled.py", name)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
