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
[ "${1:-}" = --version ] && { echo "QEMU emulator version 9.0.0 (stub teste)"; exit 0; }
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
            stub = make_stub(d, '[ "${1:-}" = --version ] && { echo "QEMU emulator version 9.0.0 (stub)"; exit 0; }\nsleep 30\n')
            r = self.run_smoke(d, stub, "", timeout="2")
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("log QEMU vazio", r.stderr)

    def test_self_test_negatives(self):
        r = subprocess.run(["bash", str(SCRIPT), "--self-test"],
                           capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("40/40", r.stdout)

    def test_virt_mode_omits_dtb_and_uses_pl011_earlycon(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t); make_fixtures(d)
            stub = make_stub(d, 'printf "%s\n" "$@" > "$STUB_ARGS"\n' + STUB_LOG)
            env = dict(os.environ, QEMU_BIN=str(stub), QEMU_SMOKE_TIMEOUT="3",
                       STUB_LINES="Linux version 7.3.11\nRun /init as init process",
                       STUB_RC="0", STUB_ARGS=str(d / "args.txt"))
            r = subprocess.run(["bash", str(SCRIPT), "--virt", str(d / "Image")],
                               capture_output=True, text=True, timeout=30, env=env)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            args = (d / "args.txt").read_text()
            self.assertNotIn("-dtb", args)
            self.assertIn("earlycon=pl011,0x09000000", args)
            self.assertIn("keep_bootcon", args)

    def test_fail_gic_abort_diagnosed(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t); make_fixtures(d)
            stub = make_stub(d, STUB_LOG)
            r = self.run_smoke(d, stub, "Linux version 7.3.11\nInternal error: synchronous external abort\npc : gic_of_init+0x78\nKernel panic - not syncing: Attempted to kill the idle task!")
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("gic_of_init", r.stderr)

    def test_fail_stale_log_not_reused(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t); make_fixtures(d)
            stub = make_stub(d, "exit 1\n")
            (d / "stale.log").write_text("Linux version 7.3\nRun /init\n")
            r = self.run_smoke(d, stub, "", extra_env={"QEMU_SMOKE_LOG": str(d / "stale.log")})
            self.assertNotEqual(r.returncode, 0)

    def test_fail_initramfs_without_run_init(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t); make_fixtures(d)
            (d / "initrd").write_bytes(b"070701" + b"0" * 104)
            stub = make_stub(d, STUB_LOG)
            env = dict(os.environ, QEMU_BIN=str(stub), QEMU_SMOKE_TIMEOUT="3",
                       STUB_LINES="Linux version 7.3\nKernel panic: VFS: Unable to mount root fs",
                       STUB_RC="0")
            r = subprocess.run(["bash", str(SCRIPT), str(d / "Image"),
                                str(d / "rodin.dtb"), str(d / "initrd")],
                               capture_output=True, text=True, timeout=30, env=env)
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("Run /init", r.stderr)

    def test_fail_gic_abort_even_with_vfs_marker(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t); make_fixtures(d)
            stub = make_stub(d, STUB_LOG)
            r = self.run_smoke(d, stub, "Linux version 7.3\nsynchronous external abort\ngic_of_init\nKernel panic: VFS: Unable to mount root fs")
            self.assertNotEqual(r.returncode, 0)

    def test_fail_panic_before_late_marker(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t); make_fixtures(d)
            stub = make_stub(d, STUB_LOG)
            r = self.run_smoke(d, stub, "Linux version 7.3\nKernel panic - not syncing: early\nRun /init")
            self.assertNotEqual(r.returncode, 0)

    def test_timeout_over_60_rejected(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t); make_fixtures(d)
            stub = make_stub(d, STUB_LOG)
            r = self.run_smoke(d, stub, "Linux version 7.3.11\nRun /init", timeout="61")
            self.assertNotEqual(r.returncode, 0)

    def run_virt(self, d, stub, lines, rc="0", initrd=False, extra_env=None):
        env = dict(os.environ, QEMU_BIN=str(stub), QEMU_SMOKE_TIMEOUT="3",
                   STUB_LINES=lines, STUB_RC=rc)
        if extra_env:
            env.update(extra_env)
        cmd = ["bash", str(SCRIPT), "--virt", str(d / "Image")]
        if initrd:
            (d / "initrd").write_bytes(b"070701" + b"0" * 104)
            cmd.append(str(d / "initrd"))
        return subprocess.run(cmd, capture_output=True, text=True,
                              timeout=30, env=env)

    def test_fail_virt_vfs_panic_is_not_proof(self):
        # --virt sem rootfs: panic VFS prova só que NÃO chegou ao /init
        with tempfile.TemporaryDirectory() as t:
            d = Path(t); make_fixtures(d)
            stub = make_stub(d, STUB_LOG)
            r = self.run_virt(d, stub, "Linux version 7.3.11\nKernel panic - not syncing: VFS: Unable to mount root fs on unknown-block(0,0)")
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("panic VFS", r.stderr)

    def test_fail_virt_freeing_without_run_init(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t); make_fixtures(d)
            stub = make_stub(d, STUB_LOG)
            r = self.run_virt(d, stub, "Linux version 7.3.11\nFreeing unused kernel image")
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("Run /init", r.stderr)

    def test_fail_virt_panic_after_initramfs_ok(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t); make_fixtures(d)
            stub = make_stub(d, STUB_LOG)
            r = self.run_virt(d, stub, "Linux version 7.3.11\nRun /init as init process\nRODIN_INITRAMFS_OK\nKernel panic - not syncing: late", initrd=True)
            self.assertNotEqual(r.returncode, 0)

    def test_fail_virt_timeout_after_ok_marker(self):
        # marcador perfeito mas QEMU morto por timeout (hang): FAIL
        with tempfile.TemporaryDirectory() as t:
            d = Path(t); make_fixtures(d)
            stub = make_stub(d, STUB_LOG)
            r = self.run_virt(d, stub, "Linux version 7.3.11\nRun /init as init process\nRODIN_INITRAMFS_OK", rc="124", initrd=True)
            self.assertNotEqual(r.returncode, 0)

    def test_pass_virt_initramfs_ok_clean_exit(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t); make_fixtures(d)
            stub = make_stub(d, STUB_LOG)
            r = self.run_virt(d, stub, "Linux version 7.3.11\nRun /init as init process\nRODIN_INITRAMFS_OK", initrd=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("QEMU_SMOKE_OK", r.stdout)

    def test_fail_virt_stale_symlink_log_target_intact(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t); make_fixtures(d)
            stub = make_stub(d, "exit 1\n")
            (d / "alvo.log").write_text("Linux version 7.3\nRun /init\nRODIN_INITRAMFS_OK\n")
            (d / "link.log").symlink_to(d / "alvo.log")
            r = self.run_virt(d, stub, "", initrd=True,
                              extra_env={"QEMU_SMOKE_LOG": str(d / "link.log")})
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("RODIN_INITRAMFS_OK", (d / "alvo.log").read_text())

    def test_fail_log_alias_image_preserves_image(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t); make_fixtures(d)
            stub = make_stub(d, STUB_LOG)
            before = (d / "Image").read_bytes()
            r = self.run_virt(d, stub, "Linux version 7.3\nRun /init",
                              extra_env={"QEMU_SMOKE_LOG": str(d / "Image")})
            self.assertNotEqual(r.returncode, 0)
            self.assertEqual((d / "Image").read_bytes(), before)

    def test_fail_log_dev_null_rejected(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t); make_fixtures(d)
            stub = make_stub(d, STUB_LOG)
            r = self.run_virt(d, stub, "Linux version 7.3\nRun /init",
                              extra_env={"QEMU_SMOKE_LOG": "/dev/null"})
            self.assertNotEqual(r.returncode, 0)
            self.assertTrue(Path("/dev/null").exists())


if __name__ == "__main__":
    unittest.main()
