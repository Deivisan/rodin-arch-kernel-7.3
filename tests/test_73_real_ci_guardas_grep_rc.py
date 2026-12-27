#!/usr/bin/env python3
"""caca-1109-10 shell-rc: if-grep no ci-guardas confundia erro do
grep (rc>=2: dir ilegivel, regex quebrada) com sem-match (rc=1):
os dois caiam no else e a guarda passava verde sem procurar nada.
ban/ban_filtro separam 0=achou, 1=limpo, >=2=FAIL. NAO-FLASHABLE.
"""
import pathlib
import re
import subprocess
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
GUARDAS = ROOT / ".github" / "workflows" / "ci-guardas.yml"


def funcoes(texto):
    ini = texto.index("          ban() {")
    fim = texto.index("\n          }\n", texto.index("ban_filtro() {"))
    bloco = texto[ini:fim + len("\n          }\n")]
    return "\n".join(l[10:] if l.startswith("          ") else l
                     for l in bloco.splitlines())


def roda(texto, cmd):
    script = "set -euo pipefail\n" + funcoes(texto) + "\n" + cmd + "\n"
    return subprocess.run(["bash", "-c", script], cwd=ROOT,
                          capture_output=True, text=True, timeout=30)


class TestGuardasGrepRc(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.texto = GUARDAS.read_text()

    def test_sem_if_grep_cru(self):
        self.assertIsNone(re.search(r"^\s*if grep", self.texto, re.M),
                          "if grep cru voltou: erro rc>=2 vira sem-match")
        self.assertGreaterEqual(self.texto.count("if ban grep"), 12)
        self.assertGreaterEqual(self.texto.count("if ban_filtro"), 4)

    def test_mutante_if_grep_e_pego(self):
        mutante = self.texto.replace("if ban grep", "if grep", 1)
        self.assertIsNotNone(re.search(r"^\s*if grep", mutante, re.M))

    def test_ban_achou_e_limpo(self):
        r = roda(self.texto,
                 "if ban grep -rnE 'ci-guardas' .github/workflows/; "
                 "then echo ACHOU; else echo LIMPO; fi")
        self.assertIn("ACHOU", r.stdout, r.stderr)
        r = roda(self.texto,
                 "if ban grep -rnE 'padrao-ausente-1109' "
                 ".github/workflows/; then echo ACHOU; "
                 "else echo LIMPO; fi")
        self.assertIn("LIMPO", r.stdout, r.stderr)
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_ban_erro_do_grep_reprova(self):
        r = roda(self.texto,
                 "if ban grep -rnE 'x' /nonexistent-rodin-1109/; "
                 "then echo ACHOU; else echo LIMPO; fi; echo SOBREVIVEU")
        self.assertEqual(r.returncode, 1)
        self.assertIn("guarda nao executou", r.stderr)
        self.assertNotIn("SOBREVIVEU", r.stdout)

    def test_ban_filtro(self):
        r = roda(self.texto,
                 "if ban_filtro 'ci-guardas' 'ci-guardas' "
                 ".github/workflows/; then echo ACHOU; "
                 "else echo LIMPO; fi")
        self.assertIn("LIMPO", r.stdout, r.stderr)
        r = roda(self.texto,
                 "if ban_filtro 'ci-guardas' 'padrao-ausente-1109' "
                 ".github/workflows/; then echo ACHOU; "
                 "else echo LIMPO; fi")
        self.assertIn("ACHOU", r.stdout, r.stderr)
        r = roda(self.texto,
                 "if ban_filtro 'x' 'y' /nonexistent-rodin-1109/; "
                 "then echo ACHOU; else echo LIMPO; fi; echo SOBREVIVEU")
        self.assertEqual(r.returncode, 1)
        self.assertIn("guarda nao executou", r.stderr)
        self.assertNotIn("SOBREVIVEU", r.stdout)


if __name__ == "__main__":
    unittest.main()
