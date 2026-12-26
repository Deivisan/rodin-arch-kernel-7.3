import copy
import glob
import json
import os
import subprocess
import sys
import unittest

ROOT = os.path.join(os.path.dirname(__file__), "..")
LANE = os.path.join(ROOT, "lab", "swarm", "w1-73-initramfs")
sys.path.insert(0, LANE)
import check_initramfs as chk  # noqa: E402


def load(name):
    with open(os.path.join(LANE, "fixtures", name), encoding="utf-8") as fh:
        return json.load(fh)


class Fixtures(unittest.TestCase):
    def test_contagem_minima(self):
        self.assertGreaterEqual(
            len(glob.glob(os.path.join(LANE, "fixtures", "*.json"))), 12)

    def test_pass_e_fail(self):
        for path in sorted(glob.glob(os.path.join(LANE, "fixtures", "*.json"))):
            name = os.path.basename(path)
            with self.subTest(name=name):
                errs = chk.validate(load(name))
                if name.startswith("pass-"):
                    self.assertEqual(errs, [])
                else:
                    self.assertTrue(errs, name)

    def test_manifest_honesto_igual_fixture(self):
        with open(os.path.join(LANE, "manifest.json"), encoding="utf-8") as fh:
            self.assertEqual(json.load(fh), load("pass-honesto.json"))

    def test_manifest_nao_flashable_hw_zero(self):
        d = load("pass-honesto.json")
        self.assertEqual(d["claimed_verdict"], "NAO-FLASHABLE")
        self.assertIs(d["flashable"], False)
        self.assertIs(d["authorizes_flash"], False)
        self.assertIs(d["executes_hardware"], False)
        self.assertEqual(d["score"]["hw_percent"], 0)
        self.assertEqual(d["gates"][5]["status"], "blocked")


class MutacoesFailClosed(unittest.TestCase):
    def setUp(self):
        self.doc = load("pass-honesto.json")
        self.full = load("pass-sintetico-completo.json")

    def rejeita(self, mut, base=None):
        d = copy.deepcopy(base if base is not None else self.doc)
        mut(d)
        self.assertTrue(chk.validate(d))

    def test_vazio_e_tipos(self):
        for bad in ({}, [], None, "false", 0, True, 1.5):
            self.assertTrue(chk.validate(bad))

    def test_bool_int_e_string(self):
        self.rejeita(lambda d: d.update(flashable="false"))
        self.rejeita(lambda d: d.update(authorizes_flash=0))
        self.rejeita(lambda d: d["score"].update(offline_percent=True))
        self.rejeita(lambda d: d["score"].update(hw_percent=False))
        self.rejeita(lambda d: d["initramfs"].update(entry_count="128"),
                     base=self.full)
        self.rejeita(lambda d: d["initramfs"].update(archive_size_bytes=-1),
                     base=self.full)

    def test_chaves_exatas(self):
        self.rejeita(lambda d: d.pop("components"))
        self.rejeita(lambda d: d["initramfs"].update(extra=1))
        self.rejeita(lambda d: d["components"].pop("console"))
        self.rejeita(lambda d: d["components"].update(extra={
            "status": "unknown", "evidence": []}))
        self.rejeita(lambda d: d["gates"][0].update(extra=1))
        self.rejeita(lambda d: d["early_userspace"].pop("init"))

    def test_arquivo_exige_builder_e_compressao(self):
        self.rejeita(lambda d: d["initramfs"].update(
            archive_sha256="a" * 64, archive_size_bytes=1048576,
            entry_count=128))
        self.rejeita(lambda d: d["initramfs"].update(
            builder_status="unverified"), base=self.full)
        self.rejeita(lambda d: d["initramfs"].update(
            compression="unknown"), base=self.full)
        self.rejeita(lambda d: d["initramfs"].update(
            format="unknown"), base=self.full)

    def test_root_estavel_e_fonte_primaria(self):
        for bad in ("/dev/sda1", "/dev/block/by-name/root", "PARTUUID=xyz",
                    "LABEL=", "root=/dev/mmcblk0p1"):
            self.rejeita(lambda d, b=bad: d["initramfs"].update(
                root_device=b), base=self.full)
        self.rejeita(lambda d: d["initramfs"].update(
            root_device="LABEL=rootfs"))  # sem fonte primaria
        self.rejeita(lambda d: d["initramfs"].update(root_fstype="ext4"))
        self.rejeita(lambda d: d["initramfs"].update(root_fstype="ntfs"),
                     base=self.full)

    def test_builder_init_coerente(self):
        self.rejeita(lambda d: d["early_userspace"].update(init="systemd"),
                     base=self.full)
        self.rejeita(lambda d: d["initramfs"].update(builder="dracut"),
                     base=self.full)
        self.rejeita(lambda d: d["early_userspace"].update(
            init="undecided"), base=self.full)

    def test_modulos(self):
        self.rejeita(lambda d: d["initramfs"].update(
            kernel_modules_status="modules-missing"), base=self.full)
        self.rejeita(lambda d: d["initramfs"].update(
            kernel_modules_status="unknown"), base=self.full)
        self.rejeita(lambda d: d["initramfs"].update(
            kernel_modules_status="modules-included"))

    def test_gates_ordem_e_g5(self):
        self.rejeita(lambda d: d["gates"].reverse())
        self.rejeita(lambda d: d["gates"].pop())
        self.rejeita(lambda d: d["gates"][5].update(status="pending"))
        self.rejeita(lambda d: d["gates"][1].update(
            status="pass-offline",
            evidence=[{"kind": "doc", "ref": "docs/x.md",
                       "sha256": None, "rc": 0}]))
        self.rejeita(lambda d: d["gates"][0].update(evidence=[]))

    def test_evidencia_fraca(self):
        ev = {"kind": "doc", "ref": "docs/x.md", "sha256": None, "rc": 0}
        self.rejeita(lambda d: d["components"]["console"].update(
            evidence=[ev]), base=self.full)
        self.rejeita(lambda d: d["components"]["console"]["evidence"][0]
                     .update(rc=True), base=self.full)
        self.rejeita(lambda d: d["components"]["console"]["evidence"][0]
                     .update(ref="../fora.md"), base=self.full)
        self.rejeita(lambda d: d["components"]["console"]["evidence"][0]
                     .update(sha256="A" * 64), base=self.full)

    def test_score_formula(self):
        self.rejeita(lambda d: d["score"].update(offline_percent=9))
        self.rejeita(lambda d: d["score"].update(offline_percent=99),
                     base=self.full)
        self.rejeita(lambda d: d["score"].update(hw_percent=1),
                     base=self.full)

    def test_forbidden_e_vazamento(self):
        self.rejeita(lambda d: d["forbidden_actions"].append("flash"))
        self.rejeita(lambda d: d["forbidden_actions"].remove("gpt-write"))
        self.rejeita(lambda d: d["gates"][0]["evidence"][0].update(
            ref="docs/10.0.0.1.md"))


class CliEDoc(unittest.TestCase):
    def run_cli(self, *args):
        return subprocess.run(
            [sys.executable, os.path.join(LANE, "check_initramfs.py"), *args],
            capture_output=True, text=True, timeout=30)

    def test_cli_pass_e_fail(self):
        ok = self.run_cli(os.path.join(LANE, "manifest.json"))
        self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
        self.assertIn("NAO-FLASHABLE", ok.stdout)
        bad = self.run_cli(os.path.join(
            LANE, "fixtures", "fail-flashable.json"))
        self.assertEqual(bad.returncode, 1)
        self.assertIn("FAIL", bad.stdout)

    def test_cli_sem_argumento_e_inexistente(self):
        self.assertEqual(self.run_cli().returncode, 2)
        self.assertEqual(self.run_cli("nao-existe.json").returncode, 1)

    def test_doc_declara_nao_flashable(self):
        with open(os.path.join(ROOT, "docs", "swarm",
                               "w1-73-initramfs.md"),
                  encoding="utf-8") as fh:
            doc = fh.read()
        for needle in ("NAO-FLASHABLE", "G5", "HW=0", "switch-root",
                       "PARTUUID"):
            self.assertIn(needle, doc)


if __name__ == "__main__":
    unittest.main()
