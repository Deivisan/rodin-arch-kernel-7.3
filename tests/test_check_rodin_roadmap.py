#!/usr/bin/env python3
"""Negativos fail-closed do check-rodin-roadmap.py (mutação em tmp)."""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CHECKER = ROOT / "scripts" / "check-rodin-roadmap.py"


class RoadmapChecker(unittest.TestCase):
    def run_checker(self, mutate=None):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "docs").mkdir()
            shutil.copy(ROOT / "docs" / "roadmap.md", root / "docs")
            shutil.copy(ROOT / "AGENTS.md", root)
            if mutate:
                mutate(root)
            r = subprocess.run([sys.executable, str(CHECKER), str(root)],
                               capture_output=True, text=True, timeout=30)
            return r.returncode, r.stdout

    def edit(self, root, rel, old, new):
        p = root / rel
        t = p.read_text(encoding="utf-8")
        self.assertIn(old, t)
        p.write_text(t.replace(old, new, 1), encoding="utf-8")

    def test_base_pass(self):
        rc, out = self.run_checker()
        self.assertEqual(rc, 0, out)

    def test_placar_inflado(self):
        rc, out = self.run_checker(lambda r: self.edit(
            r, "docs/roadmap.md", "85,26% offline (162/190",
            "50,00% offline (162/190"))
        self.assertEqual(rc, 1, out)
        self.assertIn('FAIL roadmap', out)

    def test_faltam_errado(self):
        rc, out = self.run_checker(lambda r: self.edit(
            r, "docs/roadmap.md", "Faltam 28 células", "Faltam 10 células"))
        self.assertEqual(rc, 1, out)
        self.assertIn('FAIL roadmap', out)

    def test_hw_maior_que_offline(self):
        rc, out = self.run_checker(lambda r: self.edit(
            r, "docs/roadmap.md", "HW 0/190", "HW 60/190"))
        self.assertEqual(rc, 1, out)
        self.assertIn('FAIL roadmap', out)

    def test_g5_desbloqueado(self):
        rc, out = self.run_checker(lambda r: self.edit(
            r, "docs/roadmap.md", "BLOQUEADO", "liberado"))
        self.assertEqual(rc, 1, out)
        self.assertIn('FAIL roadmap', out)

    def test_flash_autorizado(self):
        rc, out = self.run_checker(lambda r: self.edit(
            r, "docs/roadmap.md", "Até lá: NAO-FLASHABLE.",
            "Flash autorizado."))
        self.assertEqual(rc, 1, out)
        self.assertIn('FAIL roadmap', out)

    def test_gate_removido(self):
        rc, out = self.run_checker(lambda r: self.edit(
            r, "docs/roadmap.md", "| G2 clocks", "| GX clocks"))
        self.assertEqual(rc, 1, out)
        self.assertIn('FAIL roadmap', out)

    def test_lacuna_fora_de_ordem(self):
        rc, out = self.run_checker(lambda r: self.edit(
            r, "docs/roadmap.md", "11. **Placar**", "12. **Placar**"))
        self.assertEqual(rc, 1, out)
        self.assertIn('FAIL roadmap', out)

    def test_trava_removida(self):
        rc, out = self.run_checker(lambda r: self.edit(
            r, "docs/roadmap.md", "UFS/GPT", "disco"))
        self.assertEqual(rc, 1, out)
        self.assertIn('FAIL roadmap', out)

    def test_agents_dessincronizado(self):
        rc, out = self.run_checker(lambda r: self.edit(
            r, "AGENTS.md", "placar 162/190", "placar 90/190"))
        self.assertEqual(rc, 1, out)
        self.assertIn('FAIL roadmap', out)

    def test_ip_privado(self):
        rc, out = self.run_checker(lambda r: self.edit(
            r, "docs/roadmap.md", "Nunca na VM.",
            "Nunca na VM (192.168.0.10)."))
        self.assertEqual(rc, 1, out)
        self.assertIn('FAIL roadmap', out)

    def test_credito_por_papel(self):
        rc, out = self.run_checker(lambda r: self.edit(
            r, "docs/roadmap.md",
            "nunca com markdown/checker de papel",
            "inclusive com markdown/checker"))
        self.assertEqual(rc, 1, out)
        self.assertIn('FAIL roadmap', out)


if __name__ == "__main__":
    unittest.main()
