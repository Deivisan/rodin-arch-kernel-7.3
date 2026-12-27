"""Artifact completo Image+DTB+.config+System.map+SHA256SUMS (lane41).

Fixtures sinteticas em /tmp (tempfile): valido PASSA; cada mutante
(truncar Image, flip DTB, sem System.map, hash adulterado, magic DTB
errado, extra no manifesto) REPROVA rc!=0. Registrado pelo glob
tests/test_73_real_*.py do scripts/ci/run-lane-tests.sh.
NAO-FLASHABLE, HW=0; prova de build real e do CI, aqui e o contrato.
"""
import hashlib
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
CHECKER = ROOT / "scripts/ci/check-build-artifacts.py"
IMAGE = "arch/arm64/boot/Image"
DTB = "arch/arm64/boot/dts/mediatek/mt6899-rodin.dtb"
COVERED = [IMAGE, DTB, ".config", "System.map"]


def make_image(size=8192):
    img = bytearray(size)
    img[16:24] = (size + 4096).to_bytes(8, "little")
    img[56:60] = b"ARM\x64"
    img[1024:1050] = b"Linux version 7.3.11-rodin"
    return bytes(img)


def make_dtb(size=256):
    dtb = bytearray(size)
    dtb[0:4] = b"\xd0\x0d\xfe\xed"
    dtb[4:8] = size.to_bytes(4, "big")  # totalsize
    dtb[8:12] = (40).to_bytes(4, "big")  # off_dt_struct
    return bytes(dtb)


MAP_OK = ("ffff800080000000 T _text\n"
          "ffff800080100000 T __init_begin\n"
          "ffff800081000000 D _data\n")


def build_fixture(root):
    (root / "arch/arm64/boot/dts/mediatek").mkdir(parents=True)
    (root / IMAGE).write_bytes(make_image())
    (root / DTB).write_bytes(make_dtb())
    (root / ".config").write_text("CONFIG_ARM64=y\n")
    (root / "System.map").write_text(MAP_OK)
    refresh_sums(root)


def refresh_sums(root, extra=None):
    lines = []
    for rel in COVERED:
        digest = hashlib.sha256((root / rel).read_bytes()).hexdigest()
        lines.append(f"{digest}  {rel}")
    if extra:
        lines.append(extra)
    (root / "SHA256SUMS").write_text("\n".join(lines) + "\n")


def run_checker(root):
    return subprocess.run(
        [sys.executable, "-B", str(CHECKER), str(root)],
        capture_output=True, text=True, timeout=30)


class ArtifactBuildCase(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.addCleanup(self.td.cleanup)
        self.out = pathlib.Path(self.td.name) / ".kernel-out"
        self.out.mkdir()
        build_fixture(self.out)

    def mutant(self, mutate):
        dst = pathlib.Path(self.td.name) / "mutant"
        if dst.exists():
            shutil.rmtree(dst)
        shutil.copytree(self.out, dst)
        mutate(dst)
        return run_checker(dst)

    def assert_reprova(self, proc, trecho):
        self.assertNotEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn(trecho, proc.stderr)

    def test_valido_passa(self):
        proc = run_checker(self.out)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("PASS build-artifacts", proc.stdout)

    def test_mutante_truncar_image(self):
        def m(d):
            (d / IMAGE).write_bytes((d / IMAGE).read_bytes()[:32])
            refresh_sums(d)
        self.assert_reprova(self.mutant(m), "Image")

    def test_mutante_flip_byte_dtb(self):
        def m(d):
            data = bytearray((d / DTB).read_bytes())
            data[100] ^= 0xFF
            (d / DTB).write_bytes(bytes(data))  # sem refresh: hash diverge
        self.assert_reprova(self.mutant(m), DTB)

    def test_mutante_sem_system_map(self):
        self.assert_reprova(
            self.mutant(lambda d: (d / "System.map").unlink()),
            "System.map")

    def test_mutante_hash_adulterado(self):
        def m(d):
            txt = (d / "SHA256SUMS").read_text()
            (d / "SHA256SUMS").write_text(
                ("1" if txt[0] == "0" else "0") + txt[1:])
        self.assert_reprova(self.mutant(m), "SHA256SUMS")

    def test_mutante_magic_dtb_errado(self):
        def m(d):
            data = bytearray((d / DTB).read_bytes())
            data[0:4] = b"\xde\xad\xbe\xef"
            (d / DTB).write_bytes(bytes(data))
            refresh_sums(d)
        self.assert_reprova(self.mutant(m), "magic DTB")

    def test_mutante_extra_no_manifesto(self):
        def m(d):
            refresh_sums(d, extra="0" * 64 + "  extra.bin")
        self.assert_reprova(self.mutant(m), "extra")


if __name__ == "__main__":
    unittest.main()
