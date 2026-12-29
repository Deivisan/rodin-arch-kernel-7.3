"""Gate fail-closed suspend/resume (vigia0327 lane9): pass + mutantes."""
import subprocess
import sys
import unittest
from pathlib import Path

LAB = (Path(__file__).resolve().parents[1]
       / "lab/swarm/vigia0327-lane9-suspend")


class TestSuspendGate(unittest.TestCase):
    def test_pass_nao_creditado(self):
        r = subprocess.run(
            [sys.executable, str(LAB / "check_suspend_gate.py"),
             str(LAB / "fixtures/pass-nao-creditado")],
            capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_run_sh_mutantes_rc_nao_zero(self):
        r = subprocess.run(["sh", str(LAB / "run.sh")],
                           capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("11 mutantes rc!=0", r.stdout)
        self.assertNotIn("esperado !=0) :: PASS", r.stdout)


if __name__ == "__main__":
    unittest.main()
