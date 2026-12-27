"""Testes lane w8-73-qemu8: auditoria do workflow, sem QEMU, <=60s.

NAO-FLASHABLE, HW=0, authorizes=false. Fixtures sinteticas provam o
checker, nunca boot real nem probe mt6899.
"""
import importlib.util
import json
import subprocess
import sys
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab" / "swarm" / "w8-73-qemu8"
FIXTURES = LANE / "fixtures"
_spec = importlib.util.spec_from_file_location(
    "qemu8_audit", LANE / "qemu8_audit.py")
qemu8_audit = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(qemu8_audit)
audit = qemu8_audit.audit_text
GOOD = (FIXTURES / "good-honesto.yml").read_text(encoding="utf-8")
MANIFEST = json.loads((FIXTURES / "manifest.json").read_text(encoding="utf-8"))


class TestQemu8WorkflowAudit(unittest.TestCase):
    def test_good_honesto_pass(self):
        v = audit(GOOD)
        self.assertTrue(v["ok"], v)
        self.assertEqual(v["verdict"], "PASS_WORKFLOW_HONEST")
        self.assertEqual(v["max_timeout_s"], 45)

    def test_verdict_travas_sempre(self):
        for text in (GOOD, "", "lixo"):
            v = audit(text)
            self.assertFalse(v["authorizes"])
            self.assertFalse(v["flashable"])
            self.assertTrue(v["nao_flashable"])
            self.assertEqual(v["hw_proof_percent"], 0)
            self.assertFalse(v["probe_mt6899_proven"])
            self.assertFalse(v["dt_rodin_credited"])
            self.assertEqual(v["dtb_source"], "virt-generated")

    def test_fixtures_todas_conferem(self):
        self.assertGreaterEqual(len(MANIFEST["fixtures"]), 15)
        for entry in MANIFEST["fixtures"]:
            with self.subTest(file=entry["file"]):
                v = audit((FIXTURES / entry["file"]).read_text(
                    encoding="utf-8"))
                self.assertIs(v["ok"], entry["ok"], v)
                if entry["code"]:
                    self.assertIn(entry["code"], v["reasons"])

    def test_fixtures_negativas_pelo_menos_12(self):
        neg = [e for e in MANIFEST["fixtures"] if not e["ok"]]
        self.assertGreaterEqual(len(neg), 12)
        self.assertGreaterEqual(
            len([e for e in MANIFEST["fixtures"] if e["ok"]]), 3)

    def test_smoke_atual_falso_rejeitado_por_varios_motivos(self):
        text = (FIXTURES / "neg-smoke-atual-falso.yml").read_text(
            encoding="utf-8")
        v = audit(text)
        self.assertFalse(v["ok"])
        for code in ("KERNEL_NOT_REAL_ARTIFACT", "RC_MASKED_OR_TRUE",
                     "UNCONDITIONAL_SUCCESS_ECHO", "MARKER_GREP_MISSING",
                     "KERNEL_SHA256_NOT_CHECKED"):
            self.assertIn(code, v["reasons"])

    def test_vazio_none_e_binario_rejeitam(self):
        for bad in ("", "   \n", None, 42, "a\x00b"):
            self.assertFalse(audit(bad)["ok"], repr(bad))

    def test_timeout_fronteira_60_61(self):
        self.assertTrue(audit(GOOD.replace("timeout 45", "timeout 60"))["ok"])
        v = audit(GOOD.replace("timeout 45", "timeout 61"))
        self.assertIn("TIMEOUT_OVER_60", v["reasons"])
        v = audit(GOOD.replace("timeout 45", "timeout 0"))
        self.assertIn("TIMEOUT_OVER_60", v["reasons"])

    def test_mascara_rc_variantes(self):
        for mut in (" || true", " || :", " || exit 0"):
            v = audit(GOOD.replace(" > serial.log 2>&1",
                                   " > serial.log 2>&1" + mut))
            self.assertIn("RC_MASKED_OR_TRUE", v["reasons"], mut)

    def test_echo_guardado_por_grep_e_set_e(self):
        # sem set -e e echo em linha separada: grep falho nao barra o echo
        v = audit(GOOD.replace("set -euo pipefail\n", ""))
        self.assertIn("UNCONDITIONAL_SUCCESS_ECHO", v["reasons"])
        # grep && echo na mesma linha guarda mesmo sem set -e
        guarded = GOOD.replace("set -euo pipefail\n", "").replace(
            'grep -q "W8-73-QEMU8-OK" serial.log\n          echo QEMU_SMOKE_OK',
            'grep -q "W8-73-QEMU8-OK" serial.log && echo QEMU_SMOKE_OK')
        self.assertTrue(audit(guarded)["ok"], audit(guarded))

    def test_comentario_nao_e_prova(self):
        v = audit(GOOD.replace("grep -q", "# grep -q"))
        self.assertIn("MARKER_GREP_MISSING", v["reasons"])
        v = audit(GOOD.replace("sha256sum -c", "# sha256sum -c"))
        self.assertFalse(v["ok"])

    def test_qemu_em_echo_nao_e_invocacao(self):
        v = audit(GOOD.replace("timeout 45 qemu-system-aarch64",
                               'echo "timeout 45 qemu-system-aarch64'))
        self.assertIn("NO_QEMU_INVOCATION", v["reasons"])

    def test_segunda_invocacao_falsa_contamina(self):
        text = (FIXTURES / "neg-segundo-qemu-falso.yml").read_text(
            encoding="utf-8")
        self.assertFalse(audit(text)["ok"])

    def test_claim_true_rejeita(self):
        claim = "authorizes" + "=true"
        v = audit(GOOD + "# " + claim + "\n")
        self.assertIn("FORBIDDEN_CLAIM_TRUE", v["reasons"])

    def test_kernel_flashavel_e_dev_rejeitam(self):
        for kernel in ("boot.img", "vbmeta.img", "/dev/null", "/dev/zero",
                       "mt6899-rodin-Image"):
            v = audit(GOOD.replace("-kernel Image", "-kernel " + kernel))
            self.assertIn("KERNEL_NOT_REAL_ARTIFACT", v["reasons"], kernel)

    def test_flags_proibidas_e_kvm(self):
        v = audit(GOOD.replace("-monitor none", "-monitor none -pflash fw.fd"))
        self.assertIn("FORBIDDEN_QEMU_FLAG", v["reasons"])
        v = audit(GOOD.replace("accel=tcg", "accel=kvm"))
        self.assertIn("ACCEL_KVM_FORBIDDEN", v["reasons"])

    def test_dtb_rodin_formas_equals_e_double_dash(self):
        # mutante lane05: -dtb= escapava de FORBIDDEN_FLAGS e passava
        for form in ("-dtb=mt6899-rodin.dtb", "--dtb=mt6899-rodin.dtb",
                     "--dtb mt6899-rodin.dtb", "-dtb board.dtb"):
            v = audit(GOOD.replace("-kernel Image",
                                   "-kernel Image " + form))
            self.assertFalse(v["ok"], form)
            self.assertIn("DTB_RODIN_FORBIDDEN" if "rodin" in form
                          else "FORBIDDEN_QEMU_FLAG", v["reasons"], form)
        # forma equals honesta continua honesta (normalizacao nao pune)
        v = audit(GOOD.replace("-machine virt,accel=tcg",
                               "-machine=virt,accel=tcg"))
        self.assertTrue(v["ok"], v)

    def test_cli_fixtures_rc0_e_rapido(self):
        start = time.monotonic()
        proc = subprocess.run(
            [sys.executable, str(LANE / "qemu8_check.py"),
             "--fixtures", str(FIXTURES)],
            capture_output=True, text=True, timeout=60)
        self.assertLess(time.monotonic() - start, 60)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertTrue(json.loads(proc.stdout)["ok"])

    def test_cli_workflow_falso_rc3(self):
        proc = subprocess.run(
            [sys.executable, str(LANE / "qemu8_check.py"),
             str(FIXTURES / "neg-smoke-atual-falso.yml"), "--json"],
            capture_output=True, text=True, timeout=60)
        self.assertEqual(proc.returncode, 3)
        self.assertEqual(json.loads(proc.stdout)["verdict"],
                         "REJECTED_FALSE_SMOKE")

    def test_cli_arquivo_ausente_rc3(self):
        proc = subprocess.run(
            [sys.executable, str(LANE / "qemu8_check.py"),
             str(FIXTURES / "nao-existe.yml")],
            capture_output=True, text=True, timeout=60)
        self.assertEqual(proc.returncode, 3)


if __name__ == "__main__":
    unittest.main()
