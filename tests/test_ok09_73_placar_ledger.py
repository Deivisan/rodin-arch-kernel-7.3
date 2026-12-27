"""Negativos ok09-73-placar: ledger pinado 54/190 HW0, mutante=BLOCKED."""
import copy
import json
import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/ok09-73-placar"
sys.path.insert(0, str(LANE))
import check_ledger as chk  # noqa: E402
import mutate_ledger  # noqa: E402

LEDGER = json.loads((LANE / "ledger.json").read_text(encoding="utf-8"))


class Ok09Ledger(unittest.TestCase):
    def test_base_pass_pin_intacto(self):
        self.assertEqual(chk.check(copy.deepcopy(LEDGER)), [])
        self.assertEqual((LEDGER["score"]["offline_numerator"],
                          LEDGER["score"]["denominator"],
                          LEDGER["score"]["hw_numerator"]), (54, 190, 0))
        self.assertIs(LEDGER["flashable"], False)
        self.assertEqual(LEDGER["verdict"], "NAO-FLASHABLE")

    def test_todas_mutacoes_recusadas(self):
        for name, d in mutate_ledger.mutations():
            with self.subTest(mutante=name):
                self.assertNotEqual(chk.check(d), [])

    def test_cli_base_e_mutante(self):
        with tempfile.TemporaryDirectory() as td:
            bom = pathlib.Path(td) / "bom.json"
            bom.write_text(json.dumps(LEDGER), encoding="utf-8")
            r = subprocess.run([sys.executable, str(LANE / "check_ledger.py"),
                                str(bom)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            mau = copy.deepcopy(LEDGER)
            mau["authorizes"] = True
            ruim = pathlib.Path(td) / "ruim.json"
            ruim.write_text(json.dumps(mau), encoding="utf-8")
            r = subprocess.run([sys.executable, str(LANE / "check_ledger.py"),
                                str(ruim)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 3, r.stdout + r.stderr)

    def test_cli_chave_duplicada_e_arg_extra(self):
        with tempfile.TemporaryDirectory() as td:
            dup = pathlib.Path(td) / "dup.json"
            dup.write_text('{"flashable": true, "flashable": false}',
                           encoding="utf-8")
            for argv in ([str(dup)], [str(dup), str(dup)]):
                r = subprocess.run([sys.executable,
                                    str(LANE / "check_ledger.py"), *argv],
                                   capture_output=True, text=True)
                self.assertEqual(r.returncode, 3, r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
