"""Testes do scripts/make-initramfs-min.sh (lane QEMU 7.3, NAO-FLASHABLE).

Negativos sempre (fail-closed). Positivo só com cross gcc aarch64 presente
(deivihome): constrói 2x, exige sha idêntico (determinístico) e confere
as entradas do cpio newc (init executável, dev/console c 5:1).
"""
import gzip
import hashlib
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "make-initramfs-min.sh"
CROSS = os.environ.get("CROSS_COMPILE", "aarch64-linux-gnu-")


def parse_newc(data: bytes):
    entries = {}
    off = 0
    while off + 110 <= len(data):
        assert data[off:off + 6] == b"070701", data[off:off + 6]
        f = [int(data[off + 6 + 8 * i:off + 14 + 8 * i], 16)
             for i in range(13)]
        ino, mode, uid, gid, nlink, mtime, size = f[:7]
        rmaj, rmin, namesize = f[9], f[10], f[11]
        name = data[off + 110:off + 110 + namesize - 1].decode()
        body = off + 110 + namesize
        body += -(110 + namesize) % 4
        entries[name] = (mode, rmaj, rmin, mtime, data[body:body + size])
        off = body + size + (-size % 4)
        if name == "TRAILER!!!":
            break
    return entries


class MakeInitramfsMinTest(unittest.TestCase):
    def test_self_test_negatives(self):
        r = subprocess.run(["bash", str(SCRIPT), "--self-test"],
                           capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("5/5", r.stdout)

    def test_rejects_directory_output(self):
        r = subprocess.run(["bash", str(SCRIPT), tempfile.gettempdir()],
                           capture_output=True, text=True, timeout=30)
        self.assertNotEqual(r.returncode, 0)

    @unittest.skipUnless(shutil.which(CROSS + "gcc"),
                         "sem cross gcc aarch64 neste host")
    def test_build_deterministic_with_console_and_init(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t)
            shas = []
            for name in ("a.cpio.gz", "b.cpio.gz"):
                r = subprocess.run(["bash", str(SCRIPT), str(d / name)],
                                   capture_output=True, text=True,
                                   timeout=60)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                self.assertIn("INITRAMFS_MIN_OK", r.stdout)
                shas.append(hashlib.sha256((d / name).read_bytes())
                            .hexdigest())
            self.assertEqual(shas[0], shas[1], "build não determinístico")
            entries = parse_newc(gzip.decompress((d / "a.cpio.gz")
                                                 .read_bytes()))
            self.assertEqual(entries["dev/console"][:4],
                             (0o020600, 5, 1, 0))
            self.assertEqual(entries["dev/null"][:3], (0o020666, 1, 3))
            mode, _, _, mtime, init = entries["init"]
            self.assertEqual((mode, mtime), (0o100755, 0))
            self.assertEqual(init[:4], b"\x7fELF")
            # e_machine AArch64 = 183 (LE, offset 18)
            self.assertEqual(int.from_bytes(init[18:20], "little"), 183)
            self.assertIn(b"RODIN_INITRAMFS_OK", init)


if __name__ == "__main__":
    unittest.main()
