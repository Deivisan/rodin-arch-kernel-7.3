"""DMA estrangeiro fail-closed (lane1844, NAO-FLASHABLE, HW=0)."""
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
CHECKER = ROOT / "scripts/check-rodin-dma-ext-disabled.py"
NEEDED = (
    "arch/arm64/configs/rodin_defconfig",
    "arch/arm64/configs/seed-off.config",
    "scripts/ci/mini-build.sh",
)


def run(root):
    return subprocess.run(
        [sys.executable, str(CHECKER), "--root", str(root)],
        capture_output=True, text=True, timeout=30)


class TestDmaExtDisabled(unittest.TestCase):
    def make_tree(self):
        tmp = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, True)
        for rel in NEEDED:
            dst = tmp / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / rel, dst)
        for frag in (ROOT / "arch/arm64/configs").glob("rodin-73-*.config"):
            shutil.copyfile(frag, tmp / "arch/arm64/configs" / frag.name)
        return tmp

    def mutate(self, root, rel, old, new):
        path = root / rel
        text = path.read_text()
        self.assertIn(old, text)
        path.write_text(text.replace(old, new, 1))

    def test_arvore_real_pass(self):
        self.assertEqual(run(ROOT).returncode, 0, run(ROOT).stderr)

    def test_religar_qcom_fail(self):
        root = self.make_tree()
        self.mutate(root, NEEDED[0], "# CONFIG_QCOM_HIDMA is not set",
                    "CONFIG_QCOM_HIDMA=y")
        self.assertNotEqual(run(root).returncode, 0)

    def test_apagar_pin_seed_fail(self):
        root = self.make_tree()
        self.mutate(root, NEEDED[1], "# CONFIG_FSL_EDMA is not set\n", "")
        self.assertNotEqual(run(root).returncode, 0)

    def test_pin_falso_em_comentario_fail(self):
        root = self.make_tree()
        self.mutate(root, NEEDED[0], "# CONFIG_PL330_DMA is not set",
                    "# nota: # CONFIG_PL330_DMA is not set (mentira)")
        self.assertNotEqual(run(root).returncode, 0)

    def test_fragmento_liga_fail(self):
        root = self.make_tree()
        frag = next((root / "arch/arm64/configs").glob("rodin-73-*.config"))
        frag.write_text(frag.read_text() + "CONFIG_XILINX_DMA=m\n")
        self.assertNotEqual(run(root).returncode, 0)

    def test_checker_orfao_fail(self):
        root = self.make_tree()
        self.mutate(root, NEEDED[2],
                    'python3 "$ROOT/scripts/check-rodin-dma-ext-disabled.py"'
                    ' --root "$ROOT"\n', "")
        self.assertNotEqual(run(root).returncode, 0)


if __name__ == "__main__":
    unittest.main()
