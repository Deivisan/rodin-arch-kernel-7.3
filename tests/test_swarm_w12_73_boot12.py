import copy, json, os, sys, unittest
LAB = os.path.join(os.path.dirname(__file__), "..", "lab", "swarm", "w12-73-boot12")
sys.path.insert(0, os.path.abspath(LAB))
from boot12_check import check
from boot12_graph import fingerprint, drawing_lines, has_cycle
from boot12_model import EDGES, CHAIN_ORDER

BASE = json.load(open(os.path.join(LAB, "manifest.example.json")))
CUR = json.load(open(os.path.join(LAB, "manifest.current.json")))
NEG = json.load(open(os.path.join(LAB, "negatives.json")))


def mut(fn):
    m = copy.deepcopy(BASE); fn(m); return check(m)


class Boot12(unittest.TestCase):
    def test_current_ok_gates_fechados(self):
        self.assertEqual(check(CUR), [])
        self.assertTrue(all(g["state"] == "closed" for g in CUR["gates"]))
        self.assertEqual([g["id"] for g in CUR["gates"]], CHAIN_ORDER)
    def test_example_ok(self): self.assertEqual(check(BASE), [])
    def test_nao_flashable(self):
        self.assertIs(CUR["flashable"], False)
        self.assertIs(CUR["authorizes"], False)
        self.assertEqual(CUR["hw_proof"], 0)
    def test_neg_count(self): self.assertGreaterEqual(len(NEG), 12)
    def test_gate_aberto(self):
        self.assertIn("E_GATE_NOT_CLOSED", mut(lambda m: m["gates"][3].update(state="open")))
    def test_gate_pass(self):
        self.assertIn("E_GATE_NOT_CLOSED", mut(lambda m: m["gates"][5].update(state="pass")))
    def test_bypass(self):
        self.assertIn("E_EDGE_BYPASS", mut(lambda m: m["edges"].append(
            {"src": "rom_boot", "dst": "kernel", "via_gate": "G3"})))
    def test_reverso_ciclo(self):
        e = mut(lambda m: m["edges"].append({"src": "kernel", "dst": "lk", "via_gate": "G2"}))
        self.assertIn("E_EDGE_REVERSE", e); self.assertIn("E_CYCLE", e)
    def test_self(self):
        self.assertIn("E_EDGE_SELF", mut(lambda m: m["edges"][0].update(dst="rom_boot")))
    def test_edge_gate_errado(self):
        self.assertIn("E_EDGE_GATE", mut(lambda m: m["edges"][0].update(via_gate="G5")))
    def test_inalcancavel(self):
        self.assertIn("E_UNREACHABLE", mut(lambda m: m["edges"].pop(2)))
    def test_node_gate_errado(self):
        self.assertIn("E_NODE_GATE", mut(lambda m: m["nodes"][2].update(gate="G0")))
    def test_node_nao_desenhado(self):
        self.assertIn("E_NODE_UNDRAWN", mut(lambda m: m["nodes"][1].update(drawn=False)))
    def test_desenho_adulterado(self):
        self.assertIn("E_DRAWING_LINES", mut(lambda m: m["drawing"].update(lines=["x"])))
    def test_fingerprint(self):
        self.assertIn("E_DRAWING_FINGERPRINT",
                      mut(lambda m: m["drawing"].update(fingerprint="0" * 64)))
        self.assertEqual(BASE["drawing"]["fingerprint"], fingerprint(EDGES))
    def test_totais(self):
        self.assertIn("E_TOTALS", mut(lambda m: m["totals"].update(open_gates=1)))
    def test_authorizes_hw(self):
        self.assertIn("E_AUTHORIZES", mut(lambda m: m.update(authorizes=True)))
        self.assertIn("E_HW_PROOF", mut(lambda m: m.update(hw_proof=1)))
        self.assertIn("E_HW_PROOF", mut(lambda m: m.update(hw_proof=True)))
    def test_ordem_e_prior(self):
        self.assertIn("E_CHAIN_ORDER", mut(lambda m: m.update(chain_order=CHAIN_ORDER[::-1])))
        self.assertIn("E_PRIOR_LAYERS", mut(lambda m: m["prior_layers"].pop()))
    def test_note_tokens(self):
        self.assertIn("E_WRITE_TOKEN", mut(lambda m: m.update(note="rodar fastboot depois")))
        self.assertIn("E_HW_CLAIM", mut(lambda m: m.update(note="booted on rodin ontem")))
    def test_sem_bloqueio_e_dup(self):
        self.assertIn("E_GATE_BLOCKERS", mut(lambda m: m["gates"][0].update(blockers=[])))
        self.assertIn("E_EDGE_DUP", mut(lambda m: m["edges"].append(dict(m["edges"][0]))))
    def test_grafo_sem_ciclo_desenho(self):
        self.assertFalse(has_cycle(EDGES))
        self.assertEqual(BASE["drawing"]["lines"], drawing_lines())


if __name__ == "__main__":
    unittest.main()
