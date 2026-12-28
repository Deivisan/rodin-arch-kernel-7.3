"""Testes do scripts/make-initramfs-min.sh (lane QEMU 7.3, NAO-FLASHABLE).

Negativos sempre (fail-closed). Positivo C só com cross gcc aarch64
presente (local build machine/CI): constrói 2x, exige sha idêntico
(determinístico) e confere as entradas do cpio newc (init executável,
dev/console c 5:1). Positivo busybox usa ELF AArch64 estático sintético
(só empacotamento, nunca execução) ou BUSYBOX_ARM64 real se apontado:
2x determinístico, /init script com marcador+poweroff/halt, sem rede,
e --list aprovando o gerado e rejeitando lixo.
"""
import gzip
import hashlib
import os
import shutil
import struct
import subprocess
import sys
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


def fake_busybox_arm64() -> bytes:
    """ELF64 AArch64 mínimo sem INTERP + nomes de applets.

    Só p/ testar validação/empacotamento no host; não é executável
    de verdade e nunca roda (HW=0, sem QEMU neste teste).
    """
    ident = b"\x7fELF" + bytes([2, 1, 1, 0]) + b"\0" * 8
    header = struct.pack(
        "<16sHHIQQQIHHHHHH", ident, 2, 183, 1, 0, 0, 0, 0,
        64, 56, 0, 64, 0, 0)
    applets = b"\0".join(
        [b"sh", b"echo", b"mount", b"sync", b"poweroff", b"halt",
         b"sleep"]) + b"\0"
    return header + applets


class MakeInitramfsMinTest(unittest.TestCase):
    def run_script(self, *args, **kwargs):
        return subprocess.run(["bash", str(SCRIPT), *args],
                              capture_output=True, timeout=60, **kwargs)

    def test_self_test_negatives(self):
        r = self.run_script("--self-test", text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("10/10", r.stdout)

    def test_rejects_directory_output(self):
        r = self.run_script(tempfile.gettempdir(), text=True)
        self.assertNotEqual(r.returncode, 0)

    def test_busybox_missing_rejected(self):
        r = self.run_script("--busybox", "/nonexistent/busybox",
                            "out.cpio.gz", text=True)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("INITRAMFS_MIN_FAIL", r.stderr)

    def test_busybox_non_elf_rejected(self):
        r = self.run_script("--busybox", str(SCRIPT), "out.cpio.gz",
                            text=True)
        self.assertNotEqual(r.returncode, 0)

    def test_busybox_wrong_arch_or_dynamic_rejected(self):
        # python do host: x86_64 dinâmico aqui, dinâmico no aarch64;
        # nos dois casos o gate (arch ou INTERP) tem que rejeitar.
        r = self.run_script("--busybox", sys.executable, "out.cpio.gz",
                            text=True)
        self.assertNotEqual(r.returncode, 0)

    def test_list_garbage_rejected(self):
        r = self.run_script("--list", str(SCRIPT), text=True)
        self.assertNotEqual(r.returncode, 0)
        r = self.run_script("--list", "-", input=b"lixo")
        self.assertNotEqual(r.returncode, 0)

    def test_busybox_pack_deterministic_and_listed(self):
        real = os.environ.get("BUSYBOX_ARM64", "")
        with tempfile.TemporaryDirectory() as t:
            d = Path(t)
            if real and Path(real).is_file():
                bb = Path(real)
            else:
                bb = d / "busybox-arm64"
                bb.write_bytes(fake_busybox_arm64())
                bb.chmod(0o755)
            shas = []
            for name in ("a.cpio.gz", "b.cpio.gz"):
                r = self.run_script("--busybox", str(bb), str(d / name),
                                    text=True)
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
            self.assertEqual(entries["bin/busybox"][0], 0o100755)
            self.assertEqual(entries["bin/busybox"][4],
                             bb.read_bytes())
            mode, _, _, mtime, init = entries["init"]
            self.assertEqual((mode, mtime), (0o100755, 0))
            self.assertTrue(init.startswith(b"#!/bin/busybox sh"))
            self.assertIn(b"RODIN_INITRAMFS_OK", init)
            self.assertIn(b"poweroff -f", init)
            self.assertIn(b"halt -f", init)
            for net in (b"ifconfig", b"ip link", b"udhcpc", b"wget",
                        b"curl", b"mount -t ext", b"/dev/mmc",
                        b"/dev/sd"):
                self.assertNotIn(net, init)
            self.assertTrue(all(e[3] == 0 for e in entries.values()))
            # --list aprova o gerado (arquivo e stdin) e lista entradas
            r = self.run_script("--list", str(d / "a.cpio.gz"),
                                text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("INITRAMFS_LIST_OK", r.stdout)
            self.assertIn("bin/busybox", r.stdout)
            self.assertIn("dev/console", r.stdout)
            r = self.run_script("--list", "-",
                                input=(d / "a.cpio.gz").read_bytes(),
                                text=False)
            self.assertEqual(r.returncode, 0, r.stderr.decode())
            # saída "-" é o mesmo cpio.gz binário no stdout
            r = self.run_script("--busybox", str(bb), "-")
            self.assertEqual(r.returncode, 0, r.stderr.decode())
            self.assertEqual(hashlib.sha256(r.stdout).hexdigest(),
                             shas[0])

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
