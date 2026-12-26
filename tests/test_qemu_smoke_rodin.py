"""Testes do scripts/qemu-smoke-rodin.sh (lane 7.3 K, NAO-FLASHABLE).

Usa stub de QEMU (script próprio, gerado no tmp do teste) para provar
veredito PASS/FAIL sem kernel real; negativos provam fail-closed.
Roda em <60s: timeouts do smoke nos testes são 2-3s.
"""
import os
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "qemu-smoke-rodin.sh"


def make_fixtures(d: Path):
    img = bytearray(4096)
    img[56:60] = b"ARM\x64"
    (d / "Image").write_bytes(bytes(img))
    dtb = bytearray(1024)
    dtb[0:4] = bytes.fromhex("d00dfeed")
    (d / "rodin.dtb").write_bytes(bytes(dtb))


def make_stub(d: Path, body: str) -> Path:
    stub = d / "qemu-stub"
    stub.write_text("#!/usr/bin/env bash\n" + body)
    stub.chmod(stub.stat().st_mode | stat.S_IEXEC)
    return stub


# stub que escreve no -serial file:<log> como o QEMU real faria
STUB_LOG = r'''
log=""
prev=""
for a in "$@"; do
  case "$prev" in -serial) log="${a#file:}";; esac
  prev="$a"
done
[ -n "$log" ] || exit 9
printf '%s\n' "$STUB_LINES" > "$log"
exit "${STUB_RC:-0}"
'''


class QemuSmokeRodinTest(unittest.TestCase):
    def run_smoke(self, d, stub, lines, rc="0", timeout="3", extra_env=None):
        env = dict(os.environ, QEMU_BIN=str(stub), QEMU_SMOKE_TIMEOUT=timeout,
                   STUB_LINES=lines, STUB_RC=rc)
        if extra_env:
            env.update(extra_env)
        return subprocess.run(
            ["bash", str(SCRIPT), str(d / "Image"), str(d / "rodin.dtb")],
            capture_output=True, text=True, timeout=30, env=env)

    def test_pass_init_marker(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t); make_fixtures(d)
            stub = make_stub(d, STUB_LOG)
            r = self.run_smoke(d, stub, "Linux version 7.3.11\nRun /init as init process")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("QEMU_SMOKE_OK", r.stdout)

    def test_pass_vfs_panic_without_rootfs(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t); make_fixtures(d)
            stub = make_stub(d, STUB_LOG)
            r = self.run_smoke(d, stub, "Linux version 7.3.11\nKernel panic - not syncing: VFS: Unable to mount root fs on unknown-block(0,0)")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_fail_early_panic(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t); make_fixtures(d)
            stub = make_stub(d, STUB_LOG)
            r = self.run_smoke(d, stub, "Linux version 7.3.11\nKernel panic - not syncing: Attempted to kill the idle task!")
            self.assertNotEqual(r.returncode, 0)

    def test_fail_no_linux_version(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t); make_fixtures(d)
            stub = make_stub(d, STUB_LOG)
            r = self.run_smoke(d, stub, "UEFI firmware only, no kernel")
            self.assertNotEqual(r.returncode, 0)

    def test_fail_hang_times_out(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t); make_fixtures(d)
            stub = make_stub(d, "sleep 30\n")
            r = self.run_smoke(d, stub, "", timeout="2")
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("log QEMU vazio", r.stderr)

    def test_self_test_negatives(self):
        r = subprocess.run(["bash", str(SCRIPT), "--self-test"],
                           capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("10/10", r.stdout)

    def test_timeout_over_60_rejected(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t); make_fixtures(d)
            stub = make_stub(d, STUB_LOG)
            r = self.run_smoke(d, stub, "Linux version 7.3.11\nRun /init", timeout="61")
            self.assertNotEqual(r.returncode, 0)


if __name__ == "__main__":
    unittest.main()
