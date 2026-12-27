"""F7: providers clk/pinctrl/iommu fail-closed (NAO-FLASHABLE, HW=0).

Checker real na arvore + mutacoes em copia temporaria dos configs,
allowlist e mini-build: religar generico/estrangeiro, apagar pin,
simbolo novo fora do censo, MT6899=m, duplicado, allowlist com
estrangeiro resolvido e wiring removido tem que FAIL. Sem skip:
arquivo ausente e FAIL, nao Skipped.
"""
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
CHECKER = ROOT / "scripts/check-rodin-providers-defconfig.py"


def run(root):
    return subprocess.run([sys.executable, str(CHECKER), "--root", str(root)],
                          capture_output=True, text=True, timeout=60)


def make_root(td):
    root = pathlib.Path(td)
    shutil.copytree(ROOT / "arch/arm64/configs",
                    root / "arch/arm64/configs")
    (root / "scripts/ci").mkdir(parents=True)
    for rel in ("scripts/ci/mini-build.sh",
                "scripts/ci/resolved-config-allowlist.txt"):
        shutil.copy(ROOT / rel, root / rel)
    return root


class ProvidersDefconfigF7(unittest.TestCase):
    def test_arvore_real_passa(self):
        self.assertTrue(CHECKER.is_file(), "checker ausente")
        r = run(ROOT)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("170 pins", r.stdout)

    def test_mutacoes_falham(self):
        cases = [
            ("religa PWM", "arch/arm64/configs/rodin_defconfig",
             "# CONFIG_COMMON_CLK_PWM is not set",
             "CONFIG_COMMON_CLK_PWM=y"),
            ("religa clk MT8365 seed", "arch/arm64/configs/seed-off.config",
             "# CONFIG_COMMON_CLK_MT8365 is not set",
             "CONFIG_COMMON_CLK_MT8365=y"),
            ("religa pinctrl MT8195", "arch/arm64/configs/rodin_defconfig",
             "# CONFIG_PINCTRL_MT8195 is not set",
             "CONFIG_PINCTRL_MT8195=m"),
            ("apaga pin iommu seed", "arch/arm64/configs/seed-off.config",
             "# CONFIG_ARM_SMMU_V3 is not set\n", ""),
            ("apaga pin clk fragmento",
             "arch/arm64/configs/rodin-73-clk-ext.config",
             "# CONFIG_COMMON_CLK_RP1 is not set\n", ""),
            ("MT6899 clk=m", "arch/arm64/configs/rodin_defconfig",
             "CONFIG_COMMON_CLK_MT6899=y", "CONFIG_COMMON_CLK_MT6899=m"),
            ("MT6899 pinctrl some", "arch/arm64/configs/seed-off.config",
             "CONFIG_PINCTRL_MT6899=y\n", ""),
            ("simbolo novo fragmento",
             "arch/arm64/configs/rodin-73-clk-ext.config",
             "CONFIG_COMMON_CLK_MT6899=y",
             "CONFIG_COMMON_CLK_MT6899=y\nCONFIG_COMMON_CLK_FUTURO=y"),
            ("pin fora do censo", "arch/arm64/configs/rodin_defconfig",
             "CONFIG_COMMON_CLK_MT6899=y",
             "CONFIG_COMMON_CLK_MT6899=y\n"
             "# CONFIG_PINCTRL_FUTURO is not set"),
            ("pin duplicado", "arch/arm64/configs/rodin_defconfig",
             "# CONFIG_COMMON_CLK_PWM is not set",
             "# CONFIG_COMMON_CLK_PWM is not set\n"
             "# CONFIG_COMMON_CLK_PWM is not set"),
            # noite-1050 lane01: census so reprovava simbolo fora
            # do ALLOW_ON; MT6899 =m em fragmento/allowlist passava
            # (allowlist=m passava tambem estrangeiro+roundtrip).
            ("MT6899 clk=m fragmento clk-ext",
             "arch/arm64/configs/rodin-73-clk-ext.config",
             "CONFIG_COMMON_CLK_MT6899=y", "CONFIG_COMMON_CLK_MT6899=m"),
            ("MT6899 pinctrl=m fragmento",
             "arch/arm64/configs/rodin-73-pinctrl-gpio.config",
             "CONFIG_PINCTRL_MT6899=y", "CONFIG_PINCTRL_MT6899=m"),
            ("allowlist clk MT6899=m",
             "scripts/ci/resolved-config-allowlist.txt",
             "CONFIG_COMMON_CLK_MT6899=y", "CONFIG_COMMON_CLK_MT6899=m"),
            ("allowlist pinctrl MT6899=m",
             "scripts/ci/resolved-config-allowlist.txt",
             "CONFIG_PINCTRL_MT6899=y", "CONFIG_PINCTRL_MT6899=m"),
            ("allowlist estrangeiro",
             "scripts/ci/resolved-config-allowlist.txt",
             "CONFIG_COMMON_CLK_MT6899=y",
             "CONFIG_COMMON_CLK_MT6899=y\nCONFIG_COMMON_CLK_MT8365=y"),
            ("wiring removido", "scripts/ci/mini-build.sh",
             'python3 "$ROOT/scripts/check-rodin-providers-defconfig.py" '
             '--root "$ROOT"\n', ""),
        ]
        for name, rel, old, new in cases:
            with self.subTest(name), tempfile.TemporaryDirectory() as td:
                root = make_root(td)
                p = root / rel
                text = p.read_text()
                self.assertIn(old, text, name)
                p.write_text(text.replace(old, new, 1))
                r = run(root)
                self.assertNotEqual(r.returncode, 0, name)
                self.assertIn("FAIL providers-defconfig", r.stderr)


if __name__ == "__main__":
    unittest.main()
