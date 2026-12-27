"""Testes w3-73-qemu3: fail-closed, NAO-FLASHABLE, HW=0%, sem QEMU/rede."""
import hashlib, importlib.util, json, subprocess, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/w3-73-qemu3"
_spec = importlib.util.spec_from_file_location("check_qemu3", LANE / "check_qemu3.py")
cq = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(cq)
GOOD = (LANE / "fixtures/good.log").read_text(encoding="utf-8")
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()


class Qemu3Test(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(); self.dir = Path(self._tmp.name)
        self.kernel = self.dir / "Image"; self.kernel.write_bytes(b"k7.3" * 64)
        self.initrd = self.dir / "initramfs.cpio.gz"; self.initrd.write_bytes(b"i" * 128)

    def tearDown(self): self._tmp.cleanup()

    def manifest(self, **over):
        m = {"marker": "NAO-FLASHABLE", "flashable": False,
             "authorizes_flash": False, "probe_mt6899_proven": False,
             "hw_proof_percent": 0, "lane": "w3-73-qemu3", "timeout_s": 45,
             "machine": "virt", "cpu": "cortex-a72", "memory_mib": 512,
             "smp": 2, "cmdline": "console=ttyAMA0 rdinit=/init panic=-1",
             "kernel": str(self.kernel), "kernel_sha256": sha(self.kernel),
             "initrd": str(self.initrd), "initrd_sha256": sha(self.initrd),
             "dt_mode": "none"}
        m.update(over); return m

    def with_dt(self, fixture, mode):
        p = LANE / "fixtures" / fixture
        return self.manifest(dt_mode=mode, dt_path=str(p), dt_sha256=sha(p))

    def assertFail(self, fn, *a, **kw):
        with self.assertRaises(cq.CheckFail): fn(*a, **kw)

    # caminho feliz
    def test_01_good_log_pass_qemu_only(self):
        r = cq.check_log_text(GOOD, elapsed_s=3.2, timeout_s=45)
        self.assertEqual(r["verdict"], "PASS_QEMU_ONLY")
        self.assertIs(r["probe_mt6899_proven"], False)
        self.assertEqual(r["hw_proof_percent"], 0)

    def test_02_manifest_argv_fechado(self):
        argv = cq.build_qemu_argv(cq.validate_manifest(self.manifest()))
        self.assertIn("virt,accel=tcg", argv)
        for b in ("-drive", "-pflash", "-device", "-netdev", "-dtb"):
            self.assertNotIn(b, argv)

    def test_03_timeout_60_ok(self):
        self.assertEqual(cq.validate_timeout(60), 60.0)
        cq.check_log_text(GOOD, elapsed_s=60, timeout_s=60)

    def test_04_virt_dts_compativel_pass(self):
        m = cq.validate_manifest(self.with_dt("virt.dts", "virt_dts"))
        self.assertFalse(m["diagnostic_only"])

    def test_05_diagnostic_teto_nunca_pass(self):
        m = cq.validate_manifest(self.with_dt("virt-adaptado.dts", "diagnostic_dts"))
        self.assertTrue(m["diagnostic_only"])
        r = cq.check_log_text(GOOD, diagnostic_only=True)
        self.assertEqual(r["verdict"], "DIAGNOSTIC_ONLY")

    # teto / elapsed
    def test_06_timeout_acima_60_falha(self):
        self.assertFail(cq.validate_timeout, 60.1)
        self.assertFail(cq.validate_manifest, self.manifest(timeout_s=61))

    def test_07_timeout_invalido_falha(self):
        for bad in (0, -1, True, "45", None): self.assertFail(cq.validate_timeout, bad)

    def test_08_elapsed_acima_falha(self):
        self.assertFail(cq.check_log_text, GOOD, elapsed_s=46, timeout_s=45)
        self.assertFail(cq.check_log_text, GOOD, elapsed_s=-1, timeout_s=45)

    # manifesto NAO-FLASHABLE
    def test_09_marker_flashable_authorizes_probe_hw(self):
        for over in ({"marker": "FLASHABLE"}, {"flashable": True},
                     {"authorizes_flash": True}, {"probe_mt6899_proven": True},
                     {"hw_proof_percent": 10}, {"hw_proof_percent": True}):
            self.assertFail(cq.validate_manifest, self.manifest(**over))
        m = self.manifest(); del m["flashable"]
        self.assertFail(cq.validate_manifest, m)

    def test_10_lane_machine_cpu_mem_smp(self):
        for over in ({"lane": "w1-73-qemu"}, {"machine": "rodin"},
                     {"cpu": "mt6899"}, {"memory_mib": 128},
                     {"memory_mib": True}, {"smp": 0}, {"smp": 16}):
            self.assertFail(cq.validate_manifest, self.manifest(**over))

    def test_11_chave_desconhecida_e_extra_args(self):
        self.assertFail(cq.validate_manifest, self.manifest(surpresa=1))
        self.assertFail(cq.validate_manifest,
                        self.manifest(extra_qemu_args=["-drive", "file=/dev/sda"]))

    def test_12_artefato_flashavel_device_cmdline(self):
        boot = self.dir / "boot.img"; boot.write_bytes(b"x" * 16)
        self.assertFail(cq.validate_manifest, self.manifest(
            kernel=str(boot), kernel_sha256=sha(boot)))
        self.assertFail(cq.validate_manifest, self.manifest(kernel="/dev/block/sda"))
        self.assertFail(cq.validate_manifest, self.manifest(
            cmdline="console=ttyAMA0 fastboot flash boot"))

    def test_13_ausente_vazio_symlink_sha(self):
        self.assertFail(cq.validate_manifest, self.manifest(kernel=str(self.dir / "nope")))
        empty = self.dir / "Image.empty"; empty.write_bytes(b"")
        self.assertFail(cq.validate_manifest, self.manifest(
            kernel=str(empty), kernel_sha256=sha(empty)))
        link = self.dir / "Image.link"; link.symlink_to(self.kernel)
        self.assertFail(cq.validate_manifest, self.manifest(kernel=str(link)))
        self.assertFail(cq.validate_manifest, self.manifest(kernel_sha256="0" * 64))
        self.assertFail(cq.validate_manifest, self.manifest(initrd_sha256=None))

    def test_14_cmdline_allowlist(self):
        for bad in ("earlycon panic=-1", "console=ttyS0 rdinit=/init",
                    "console=ttyAMA0 earlycon=mtk8250,0x11001000",
                    "console=ttyAMA0 root=/dev/mmcblk0p1"):
            self.assertFail(cq.validate_manifest, self.manifest(cmdline=bad))

    # gate DT
    def test_15_rodin_dts_rejeitado_4_eixos(self):
        with self.assertRaises(cq.CheckFail) as cm:
            cq.validate_manifest(self.with_dt("rodin.dts", "virt_dts"))
        for code in ("CONSOLE_MISMATCH", "GIC_MISMATCH", "CPU_MISMATCH", "MEM_MISMATCH"):
            self.assertIn(code, str(cm.exception))

    def test_16_adaptado_em_virt_dts_falso_pass(self):
        with self.assertRaises(cq.CheckFail) as cm:
            cq.validate_manifest(self.with_dt("virt-adaptado.dts", "virt_dts"))
        self.assertIn("FALSE_PASS_RISK", str(cm.exception))

    def test_17_diagnostic_sem_rodin_ambiguo_e_rodin_mismatch(self):
        self.assertFail(cq.validate_manifest, self.with_dt("virt.dts", "diagnostic_dts"))
        self.assertFail(cq.validate_manifest, self.with_dt("rodin.dts", "diagnostic_dts"))

    def test_18_dt_modo_path_binario(self):
        self.assertFail(cq.validate_manifest, self.manifest(dt_mode="talvez"))
        p = LANE / "fixtures/virt.dts"
        self.assertFail(cq.validate_manifest, self.manifest(
            dt_mode="none", dt_path=str(p), dt_sha256=sha(p)))
        self.assertFail(cq.validate_manifest, self.manifest(dt_mode="virt_dts"))
        dtb = self.dir / "x.dtb"; dtb.write_bytes(b"\xd0\x0d\xfe\xed" + b"arm,pl011" * 4)
        self.assertFail(cq.validate_manifest, self.manifest(
            dt_mode="virt_dts", dt_path=str(dtb), dt_sha256=sha(dtb)))

    def test_19_dt_smp_mem_divergentes(self):
        p = LANE / "fixtures/virt.dts"
        self.assertFail(cq.validate_manifest, self.manifest(
            dt_mode="virt_dts", dt_path=str(p), dt_sha256=sha(p), smp=4))
        self.assertFail(cq.validate_manifest, self.manifest(
            dt_mode="virt_dts", dt_path=str(p), dt_sha256=sha(p), memory_mib=1024))

    # log fail-closed
    def test_20_log_vazio_binario_sem_header(self):
        self.assertFail(cq.check_log_text, "")
        self.assertFail(cq.check_log_text, GOOD + "\x00lixo")
        self.assertFail(cq.check_log_text, GOOD.replace("NAO-FLASHABLE", "OK", 1))
        self.assertFail(cq.check_log_text, GOOD.replace("lane=w3-73-qemu3", "lane=x"))

    def test_21_marco_ausente_ordem_versao_sentinela(self):
        self.assertFail(cq.check_log_text, GOOD.replace("W3-73-QEMU3-OK\n", ""))
        self.assertFail(cq.check_log_text, GOOD + "W3-73-QEMU3-OK\n")
        self.assertFail(cq.check_log_text, GOOD.replace("Linux version 7.3", "Linux version 6.6"))
        lines = GOOD.splitlines(True)
        self.assertFail(cq.check_log_text, "".join([lines[0], lines[4], lines[1]] + lines[2:4] + lines[5:]))

    def test_22_panic_oops_bug_mesmo_com_marcos(self):
        for bad in ("Kernel panic - not syncing", "Oops: 0000", "BUG: x",
                    "Call trace:", "Unable to mount root fs", "No working init found"):
            self.assertFail(cq.check_log_text, GOOD + bad + "\n")

    def test_25_log_gic_of_init_e_dt_rodin_nunca_pass(self):
        # mutantes lane05: sentinela + falha GIC/model rodin passava
        for bad in ("[    0.1] gic_of_init: failed to initialize GIC\n",
                    "[    0.1] No interrupt controller found\n",
                    "[    0.1] OF: fdt: xiaomi,rodin mediatek,mt6899\n"):
            with self.assertRaises(cq.CheckFail):
                cq.check_log_text(GOOD.replace(
                    "Run /init", bad + "[    0.4] Run /init"))
        with self.assertRaises(cq.CheckFail) as cm:
            cq.check_log_text(GOOD.replace(
                "linux,dummy-virt", "Xiaomi POCO X7 Pro (rodin, MT6899)"))
        self.assertIn("DT_RODIN_NAO_CREDITADO", str(cm.exception))
        # nem diagnostic_dts salva model rodin / falha de GIC
        self.assertFail(cq.check_log_text, GOOD.replace(
            "linux,dummy-virt", "rodin"), diagnostic_only=True)
        r = cq.check_log_text(GOOD)
        self.assertIs(r["dt_rodin_credited"], False)
        self.assertEqual(r["dtb_source"], "virt-generated")

    # CLI / bundle
    def _cli(self, *args):
        return subprocess.run([sys.executable, str(LANE / "check_qemu3.py"), *args],
                              capture_output=True, text=True, timeout=30)

    def test_23_cli_check_pass_fail_diagnostic_exit(self):
        log = self.dir / "boot.log"; log.write_text(GOOD, encoding="utf-8")
        for manifest, rc, verdict in (
                (self.manifest(), 0, "PASS_QEMU_ONLY"),
                (self.with_dt("virt-adaptado.dts", "diagnostic_dts"), 3, "DIAGNOSTIC_ONLY")):
            mp = self.dir / "manifest.json"; mp.write_text(json.dumps(manifest))
            r = self._cli("check", "--manifest", str(mp), "--log", str(log), "--elapsed", "3")
            self.assertEqual(r.returncode, rc, r.stderr)
            self.assertEqual(json.loads(r.stdout)["verdict"], verdict)
        log.write_text("lixo\n")
        mp.write_text(json.dumps(self.manifest()))
        r = self._cli("check", "--manifest", str(mp), "--log", str(log))
        self.assertEqual(r.returncode, 2); self.assertIn("FAIL NAO-FLASHABLE", r.stderr)

    def test_24_cli_argv_e_example(self):
        mp = self.dir / "manifest.json"; mp.write_text(json.dumps(self.manifest()))
        r = self._cli("argv", "--manifest", str(mp))
        self.assertEqual(r.returncode, 0, r.stderr)
        data = json.loads(r.stdout)
        self.assertLessEqual(data["timeout_s"], 60)
        self.assertNotIn("-dtb", data["argv"])
        ex = json.loads((LANE / "manifest.example.json").read_text())
        self.assertEqual(ex["marker"], "NAO-FLASHABLE")
        self.assertIs(ex["flashable"], False)
        self.assertIs(ex["probe_mt6899_proven"], False)
        self.assertEqual(ex["hw_proof_percent"], 0)
        self.assertLessEqual(ex["timeout_s"], 60)


if __name__ == "__main__":
    unittest.main()
