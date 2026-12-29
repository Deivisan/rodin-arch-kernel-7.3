#!/usr/bin/env python3
"""Guardrail D8 plugado (lane8 orfaos @4c435d9): checker existia e
passava nos docs, mas nenhum workflow/teste executava -- orfao
1/284 na contagem, baseline vazia, ratchet FAIL. Enforcement
apenas: zero celula, HW=0, NAO-FLASHABLE."""
import importlib.util
import pathlib
import subprocess
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
CHECKER = ROOT / "scripts/check-rodin-guardrail-d8.py"


def load():
    spec = importlib.util.spec_from_file_location(
        "check_rodin_guardrail_d8", CHECKER)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def texts_ok(mod):
    return {name: (ROOT / name).read_text(encoding="utf-8")
            for name in mod.FILES}


class GuardrailD8(unittest.TestCase):
    def test_docs_reais_passam(self):
        mod = load()
        self.assertEqual(mod.check_texts(texts_ok(mod)), [])

    def test_cli_raiz_real_rc0(self):
        r = subprocess.run(
            [sys.executable, "scripts/check-rodin-guardrail-d8.py", "."],
            cwd=ROOT, capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("PASS guardrail-d8", r.stdout)

    def test_mutante_sem_frase_obrigatoria_falha(self):
        mod = load()
        texts = texts_ok(mod)
        texts["AGENTS.md"] = texts["AGENTS.md"].replace(
            "prova executada na D8", "prova qualquer")
        self.assertTrue(any("AGENTS.md" in e
                            for e in mod.check_texts(texts)))

    def test_mutante_trava_hosted_antiga_falha(self):
        mod = load()
        texts = texts_ok(mod)
        texts["docs/GATES-E-PLACAR.md"] += "\nMarco só fecha com 7/7\n"
        self.assertTrue(any("trava hosted antiga" in e
                            for e in mod.check_texts(texts)))

    def test_mutante_arquivo_ausente_falha(self):
        mod = load()
        texts = texts_ok(mod)
        texts["docs/CI-E-RELEASE.md"] = None
        self.assertTrue(any("ausente" in e
                            for e in mod.check_texts(texts)))


if __name__ == "__main__":
    unittest.main()