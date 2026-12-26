"""Lane1842: clk estrangeiro off pinado (NAO-FLASHABLE, HW=0).

Roda o checker real na arvore e prova fail-closed com mutacoes em
copia temporaria so dos configs: religar, pin em comentario, pin
apagado, fragmento religando e MT6899 rebaixado tem que FAIL.
"""
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
CHECKER = ROOT / "scripts/check-rodin-clk-estrangeiro.py"
BANNED = ("COMMON_CLK_SCMI", "COMMON_CLK_SCPI", "COMMON_CLK_CS2000_CP",
          "COMMON_CLK_PWM", "COMMON_CLK_RS9_PCIE", "COMMON_CLK_VC3",
          "COMMON_CLK_VC5", "COMMON_CLK_XLNX_CLKWZRD")


def run(root):
    return subprocess.run([sys.executable, str(CHECKER), "--root", str(root)],
                          capture_output=True, text=True).returncode


class TestClkEstrangeiro(unittest.TestCase):
    def test_arvore_real_passa_e_mini_build_chama(self):
        self.assertEqual(run(ROOT), 0)
        mini = (ROOT / "scripts/ci/mini-build.sh").read_text()
        self.assertIn("check-rodin-clk-estrangeiro.py", mini)
        for rel in ("arch/arm64/configs/rodin_defconfig",
                    "arch/arm64/configs/seed-off.config",
                    "arch/arm64/configs/rodin-73-clk-ext.config"):
            lines = (ROOT / rel).read_text().splitlines()
            for sym in BANNED:
                self.assertEqual(lines.count(f"# CONFIG_{sym} is not set"), 1)

    def test_mutacoes_falham(self):
        cases = [
            ("religa VC5", "rodin_defconfig",
             "# CONFIG_COMMON_CLK_VC5 is not set", "CONFIG_COMMON_CLK_VC5=y"),
            ("pin em comentario", "rodin_defconfig",
             "# CONFIG_COMMON_CLK_VC5 is not set",
             "# nota # CONFIG_COMMON_CLK_VC5 is not set"),
            ("apaga pin XLNX", "seed-off.config",
             "# CONFIG_COMMON_CLK_XLNX_CLKWZRD is not set\n", ""),
            ("MT6899=m", "rodin_defconfig",
             "CONFIG_COMMON_CLK_MT6899=y", "CONFIG_COMMON_CLK_MT6899=m"),
        ]
        for name, fname, old, new in cases:
            with self.subTest(name), tempfile.TemporaryDirectory() as td:
                dst = pathlib.Path(td) / "arch/arm64/configs"
                shutil.copytree(ROOT / "arch/arm64/configs", dst)
                p = dst / fname
                text = p.read_text()
                self.assertIn(old, text)
                p.write_text(text.replace(old, new, 1))
                self.assertNotEqual(run(pathlib.Path(td)), 0)
        with tempfile.TemporaryDirectory() as td:
            dst = pathlib.Path(td) / "arch/arm64/configs"
            shutil.copytree(ROOT / "arch/arm64/configs", dst)
            frag = dst / "rodin-73-usb.config"
            frag.write_text(frag.read_text() + "CONFIG_COMMON_CLK_RS9_PCIE=m\n")
            self.assertNotEqual(run(pathlib.Path(td)), 0)


if __name__ == "__main__":
    unittest.main()
