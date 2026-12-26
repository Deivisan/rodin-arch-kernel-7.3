"""UFS fail-closed: PASS na arvore real + mutacoes FAIL. Sem HW/UFS."""
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(os.environ.get(
    "RODIN_UFS_ROOT", pathlib.Path(__file__).resolve().parent.parent))
CHECKER = pathlib.Path(os.environ.get(
    "RODIN_UFS_CHECKER",
    ROOT / "scripts/check-rodin-ufs-failclosed.py"))
REL = ("arch/arm64/boot/dts/mediatek/mt6899-storage.dtsi",
       "arch/arm64/boot/dts/mediatek/mt6899-rodin.dts",
       "arch/arm64/boot/dts/mediatek/mt6899.dtsi",
       "arch/arm64/configs/rodin_defconfig")


def run(root):
    return subprocess.run([sys.executable, str(CHECKER), "--root", str(root)],
                          capture_output=True, text=True, timeout=30)


class UfsFailClosed(unittest.TestCase):
    def mutated(self, rel, old, new):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        root = pathlib.Path(td.name)
        for r in REL:
            dst = root / r
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / r, dst)
        p = root / rel
        txt = p.read_text()
        self.assertIn(old, txt, f"mutacao sem alvo em {rel}")
        p.write_text(txt.replace(old, new, 1))
        return run(root).returncode

    def test_pass_arvore_real(self):
        rc = run(ROOT)
        self.assertEqual(rc.returncode, 0, rc.stderr)

    def test_mutacao_flip_ufshci_okay(self):
        # Ultimo disabled do storage e o ufshci; troca so esse bloco
        # via ancora no compatible dele.
        self.assertNotEqual(self.mutated(
            REL[0],
            'compatible = "mediatek,mt6899-ufshci";',
            'compatible = "mediatek,mt6899-ufshci";\n\t\t\tstatus = "okay";'), 0)

    def test_mutacao_defconfig_mediatek_y(self):
        self.assertNotEqual(self.mutated(
            REL[3], "# CONFIG_SCSI_UFS_MEDIATEK is not set",
            "CONFIG_SCSI_UFS_MEDIATEK=y"), 0)

    def test_mutacao_override_rodin_okay(self):
        self.assertNotEqual(self.mutated(
            REL[1], "/dts-v1/;",
            '/dts-v1/;\n&ufshci { status = "okay"; };'), 0)

    def test_mutacao_sem_arquivo(self):
        with tempfile.TemporaryDirectory() as td:
            self.assertNotEqual(run(pathlib.Path(td)).returncode, 0)


if __name__ == "__main__":
    unittest.main()
