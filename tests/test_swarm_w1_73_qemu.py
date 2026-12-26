"""Testes lane w1-73-qemu: checker fail-closed, QEMU<=60s, NAO-FLASHABLE.

Roda com pytest ou unittest: python3 -m unittest tests.test_swarm_w1_73_qemu
Sem QEMU instalado, sem rede, sem flash, sem push.
"""
import hashlib
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/w1-73-qemu"
_spec = importlib.util.spec_from_file_location("check_qemu", LANE / "check_qemu.py")
cq = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cq)

GOOD_LOG = (LANE / "fixtures/good.log").read_text(encoding="utf-8")


class QemuCheckerTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)
        self.kernel = self.dir / "Image"
        self.kernel.write_bytes(b"fake-kernel-7.3" * 64)
        self.initrd = self.dir / "initramfs.cpio.gz"
        self.initrd.write_bytes(b"fake-initramfs" * 32)

    def tearDown(self):
        self._tmp.cleanup()

    def manifest(self, **over):
        m = {
            "marker": "NAO-FLASHABLE", "flashable": False, "lane": "w1-73-qemu",
            "timeout_s": 45, "machine": "virt", "cpu": "cortex-a72",
            "memory_mib": 1024, "smp": 2,
            "cmdline": "console=ttyAMA0 earlycon panic=-1",
            "kernel": str(self.kernel),
            "kernel_sha256": hashlib.sha256(self.kernel.read_bytes()).hexdigest(),
            "initrd": str(self.initrd),
        }
        m.update(over)
        return m

    def assertFail(self, fn, *a, **kw):  # noqa: N802 - estilo unittest
        with self.assertRaises(cq.CheckFail):
            fn(*a, **kw)

    # --- caminho feliz ---
    def test_01_good_log_passes(self):
        r = cq.check_log_text(GOOD_LOG, elapsed_s=3.2, timeout_s=45)
        self.assertEqual(r["verdict"], "PASS")
        self.assertEqual(len(r["milestones"]), 4)

    def test_02_good_manifest_and_argv(self):
        m = cq.validate_manifest(self.manifest())
        argv = cq.build_qemu_argv(m)
        self.assertEqual(argv[0], "qemu-system-aarch64")
        self.assertIn("virt", argv)
        self.assertIn("-nographic", argv)
        for banned in ("-drive", "-pflash", "-bios", "-device"):
            self.assertNotIn(banned, argv)

    def test_03_timeout_boundary_60_ok(self):
        self.assertEqual(cq.validate_timeout(60), 60.0)
        cq.check_log_text(GOOD_LOG, elapsed_s=60, timeout_s=60)

    # --- teto 60s ---
    def test_04_timeout_over_60_fails(self):
        self.assertFail(cq.validate_timeout, 60.1)
        self.assertFail(cq.validate_manifest, self.manifest(timeout_s=61))

    def test_05_timeout_zero_negative_and_bool_fail(self):
        for bad in (0, -1, True, "45", None):
            self.assertFail(cq.validate_timeout, bad)

    def test_06_elapsed_over_timeout_or_60_fails(self):
        self.assertFail(cq.check_log_text, GOOD_LOG, elapsed_s=46, timeout_s=45)
        self.assertFail(cq.check_log_text, GOOD_LOG, elapsed_s=61, timeout_s=60)

    # --- NAO-FLASHABLE / manifesto ---
    def test_07_marker_and_flashable_required(self):
        self.assertFail(cq.validate_manifest, self.manifest(marker="FLASHABLE"))
        self.assertFail(cq.validate_manifest, self.manifest(flashable=True))
        m = self.manifest(); del m["flashable"]
        self.assertFail(cq.validate_manifest, m)

    def test_08_wrong_lane_machine_cpu_fail(self):
        self.assertFail(cq.validate_manifest, self.manifest(lane="outra"))
        self.assertFail(cq.validate_manifest, self.manifest(machine="rodin"))
        self.assertFail(cq.validate_manifest, self.manifest(cpu="mt6899"))

    def test_09_unknown_key_and_extra_args_fail(self):
        self.assertFail(cq.validate_manifest, self.manifest(surpresa=1))
        self.assertFail(cq.validate_manifest,
                        self.manifest(extra_qemu_args=["-drive", "file=/dev/sda"]))

    def test_10_flashable_artifact_and_device_fail(self):
        boot = self.dir / "boot.img"; boot.write_bytes(b"x" * 16)
        self.assertFail(cq.validate_manifest, self.manifest(
            kernel=str(boot),
            kernel_sha256=hashlib.sha256(boot.read_bytes()).hexdigest()))
        self.assertFail(cq.validate_manifest, self.manifest(kernel="/dev/block/sda"))
        self.assertFail(cq.validate_manifest, self.manifest(
            cmdline="console=ttyAMA0 fastboot flash boot"))

    def test_11_missing_empty_symlink_and_sha_mismatch_fail(self):
        self.assertFail(cq.validate_manifest, self.manifest(kernel=str(self.dir / "nope")))
        empty = self.dir / "Image.empty"; empty.write_bytes(b"")
        self.assertFail(cq.validate_manifest, self.manifest(kernel=str(empty)))
        link = self.dir / "Image.link"; link.symlink_to(self.kernel)
        self.assertFail(cq.validate_manifest, self.manifest(kernel=str(link)))
        self.assertFail(cq.validate_manifest, self.manifest(kernel_sha256="0" * 64))
        m = self.manifest(); del m["kernel_sha256"]
        self.assertFail(cq.validate_manifest, m)

    def test_12_cmdline_without_console_fails(self):
        self.assertFail(cq.validate_manifest, self.manifest(cmdline="earlycon panic=-1"))

    # --- log fail-closed ---
    def test_13_empty_binary_and_no_header_log_fail(self):
        self.assertFail(cq.check_log_text, "")
        self.assertFail(cq.check_log_text, GOOD_LOG + "\x00lixo")
        self.assertFail(cq.check_log_text, GOOD_LOG.replace("NAO-FLASHABLE", "OK", 1))

    def test_14_missing_or_out_of_order_milestone_fails(self):
        self.assertFail(cq.check_log_text, GOOD_LOG.replace("W1-73-QEMU-OK\n", ""))
        lines = GOOD_LOG.splitlines(True)
        swapped = "".join([lines[0], lines[3], lines[1], lines[2]] + lines[4:])
        self.assertFail(cq.check_log_text, swapped)
        self.assertFail(cq.check_log_text, GOOD_LOG.replace("Linux version 7.3", "Linux version 6.6"))

    def test_15_panic_oops_bug_fail_even_with_milestones(self):
        for bad in ("Kernel panic - not syncing", "Oops: 0000", "BUG: unable to handle",
                    "Call trace:", "Unable to mount root fs", "No working init found"):
            self.assertFail(cq.check_log_text, GOOD_LOG + bad + "\n")

    def test_16_duplicate_sentinel_fails(self):
        self.assertFail(cq.check_log_text, GOOD_LOG + "W1-73-QEMU-OK\n")

    def test_17_missing_log_file_fails(self):
        self.assertFail(cq.check_log_file, self.dir / "sem.log")

    # --- CLI / run ---
    def _write_manifest(self, **over):
        p = self.dir / "manifest.json"
        p.write_text(json.dumps(self.manifest(**over)), encoding="utf-8")
        return p

    def test_18_cli_check_pass_and_fail_exit_codes(self):
        log = self.dir / "boot.log"; log.write_text(GOOD_LOG, encoding="utf-8")
        ok = subprocess.run([sys.executable, str(LANE / "check_qemu.py"), "check",
                             "--manifest", str(self._write_manifest()),
                             "--log", str(log), "--elapsed", "3"],
                            capture_output=True, text=True, timeout=30)
        self.assertEqual(ok.returncode, 0, ok.stderr)
        self.assertIn("PASS NAO-FLASHABLE", ok.stdout)
        log.write_text("lixo\n", encoding="utf-8")
        bad = subprocess.run([sys.executable, str(LANE / "check_qemu.py"), "check",
                              "--manifest", str(self._write_manifest()),
                              "--log", str(log)],
                             capture_output=True, text=True, timeout=30)
        self.assertEqual(bad.returncode, 2)
        self.assertIn("FAIL NAO-FLASHABLE", bad.stderr)

    def test_19_cli_argv_prints_without_executing(self):
        r = subprocess.run([sys.executable, str(LANE / "check_qemu.py"), "argv",
                            "--manifest", str(self._write_manifest())],
                           capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)
        data = json.loads(r.stdout)
        self.assertEqual(data["marker"], "NAO-FLASHABLE")
        self.assertLessEqual(data["timeout_s"], 60)

    def test_20_run_missing_qemu_fails_closed(self):
        m = cq.validate_manifest(self.manifest())
        self.assertFail(cq.run_qemu, m, self.dir / "out.log",
                        qemu_bin="/nonexistent/qemu-system-aarch64")

    def test_21_run_rejects_wrong_qemu_binary_name(self):
        m = cq.validate_manifest(self.manifest())
        self.assertFail(cq.build_qemu_argv, m, qemu_bin="fastboot")

    def test_22_example_manifest_is_nao_flashable_and_capped(self):
        ex = json.loads((LANE / "manifest.example.json").read_text(encoding="utf-8"))
        self.assertEqual(ex["marker"], "NAO-FLASHABLE")
        self.assertIs(ex["flashable"], False)
        self.assertLessEqual(ex["timeout_s"], 60)


if __name__ == "__main__":
    unittest.main()
