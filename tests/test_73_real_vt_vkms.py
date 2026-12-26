"""VT/VT_CONSOLE/DRM_VKMS no rodin 7.3 (NAO-FLASHABLE, HW=0).

Checker chamado no mini-build; base c0393a9 sem o patch (VT off,
sem VKMS) e cada mutacao tem que ser rejeitada (fail-closed).
"""
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
CFG = ROOT / "arch/arm64/configs"
SOURCES = ("rodin_defconfig", "seed-off.config")


class TestVtVkms(unittest.TestCase):
    def test_checker_chamado_no_mini_build(self):
        mini = (ROOT / "scripts/ci/mini-build.sh").read_text()
        self.assertIn("check-rodin-vt-vkms.py", mini)

    def run_checker(self, mutate=lambda dst: None):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            dst = root / "arch/arm64/configs"
            dst.mkdir(parents=True)
            for name in SOURCES:
                shutil.copy(CFG / name, dst / name)
            mutate(dst)
            return subprocess.run(
                [sys.executable,
                 str(ROOT / "scripts/check-rodin-vt-vkms.py"),
                 "--root", str(root)],
                capture_output=True, text=True).returncode

    @staticmethod
    def edit(name, old, new):
        def mutate(dst):
            p = dst / name
            text = p.read_text()
            assert old in text, f"ancora ausente em {name}: {old}"
            p.write_text(text.replace(old, new, 1))
        return mutate

    def test_base_passa_e_mutacoes_reprovam(self):
        self.assertEqual(self.run_checker(), 0)
        mutations = {
            "vkms-builtin": self.edit(
                "rodin_defconfig", "CONFIG_DRM_VKMS=m", "CONFIG_DRM_VKMS=y"),
            "vt-modulo": self.edit(
                "rodin_defconfig", "CONFIG_VT=y", "CONFIG_VT=m"),
            "sem-vt-console": self.edit(
                "rodin_defconfig", "CONFIG_VT_CONSOLE=y\n", ""),
            "vt-desligado": self.edit(
                "rodin_defconfig", "CONFIG_VT=y", "# CONFIG_VT is not set"),
            "vkms-duplicado": self.edit(
                "rodin_defconfig", "CONFIG_DRM_VKMS=m",
                "CONFIG_DRM_VKMS=m\nCONFIG_DRM_VKMS=m"),
            "drm-modulo-dep": self.edit(
                "rodin_defconfig", "CONFIG_DRM=y", "CONFIG_DRM=m"),
            "simbolo-inexistente": self.edit(
                "rodin_defconfig", "CONFIG_DRM_VKMS=m", "CONFIG_VKMS=m"),
            "fb-religado": self.edit(
                "rodin_defconfig", "# CONFIG_FB is not set", "CONFIG_FB=y"),
            "seed-off-divergente": self.edit(
                "seed-off.config", "CONFIG_DRM_VKMS=m",
                "# CONFIG_DRM_VKMS is not set"),
        }
        for name, mutate in mutations.items():
            with self.subTest(mutacao=name):
                self.assertNotEqual(self.run_checker(mutate), 0)


if __name__ == "__main__":
    unittest.main()
