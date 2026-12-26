#!/usr/bin/env python3
import copy, json, unittest
from pathlib import Path
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]/'lab/metodologia-73/28-gates'))
from check_gates28 import check

BASE = json.loads((Path(__file__).resolve().parents[1]/"lab/metodologia-73/28-gates/gates28.json").read_text())

class TestGates28(unittest.TestCase):
    def mut(self, fn):
        d = copy.deepcopy(BASE); fn(d); self.assertTrue(check(d), "mutacao passou")
    def test_valido(self): self.assertEqual(check(copy.deepcopy(BASE)), [])
    def test_promove_g2(self): self.mut(lambda d: d["gates"]["G2"].update(verdict="PASS", **{"pass": True}))
    def test_promove_g0(self): self.mut(lambda d: d["gates"]["G0"].update(verdict="PASS"))
    def test_g5_liberado(self): self.mut(lambda d: d["gates"]["G5"].update(verdict="PASS"))
    def test_flashable_true(self): self.mut(lambda d: d.update(flashable=True))
    def test_flashable_string(self): self.mut(lambda d: d.update(flashable="false"))
    def test_authorizes(self): self.mut(lambda d: d.update(authorizes_flash=True))
    def test_hw(self): self.mut(lambda d: d.update(hw_numerator=1))
    def test_hw_bool(self): self.mut(lambda d: d.update(hw_numerator=False))
    def test_main_trocado(self): self.mut(lambda d: d.update(main_head="2cab468788ebbfae67cf09967f7ef2d257c3a947"))
    def test_ci_verde(self): self.mut(lambda d: d.update(ci_conclusion="success"))
    def test_overall_pass(self): self.mut(lambda d: d.update(overall="PASS-NAO-FLASHABLE"))
    def test_pass_count(self): self.mut(lambda d: d.update(gates_pass_current_head=3))
    def test_stale_sem_flag(self): self.mut(lambda d: d["gates"]["G3"].update(stale_or_split=False))
    def test_sem_blockers(self): self.mut(lambda d: d["gates"]["G1"].update(blockers=[]))
    def test_gate_extra(self): self.mut(lambda d: d["gates"].update(G6=d["gates"]["G5"]))
    def test_sha_adulterado(self): self.mut(lambda d: d["evidence"].update({"lab/metodologia-73/27-placar4/ledger4.json": "0" * 64}))

if __name__ == "__main__":
    unittest.main()
