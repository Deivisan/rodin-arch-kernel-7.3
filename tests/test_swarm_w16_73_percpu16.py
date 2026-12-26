import copy, json, subprocess, sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/w16-73-percpu16"
sys.path.insert(0, str(LANE))
import percpu16_checker as ck
from percpu16_matriz import MATRIZ
MODELO = json.loads((LANE / "modelo-percpu.json").read_text())
PROIB = json.loads((LANE / "proibicoes.json").read_text())

def run_modelo(d):
    ck.E.clear(); ck.check_modelo(copy.deepcopy(d)); return list(ck.E)

class Percpu16(unittest.TestCase):
    def test_pass_modelo(self): self.assertEqual(run_modelo(MODELO), [])
    def test_pass_proibicoes(self):
        ck.E.clear(); ck.check_proib(copy.deepcopy(PROIB)); self.assertEqual(ck.E, [])
    def test_invariantes(self):
        self.assertIs(MODELO["authorizes"], False); self.assertIs(MODELO["flashable"], False)
        self.assertEqual(MODELO["prova_hw"], 0); self.assertEqual(MODELO["placar"], "54/190")
        self.assertEqual(MODELO["rotulo"], "NAO-FLASHABLE")
        self.assertEqual(MODELO["acoes_permitidas"], []); self.assertIs(MODELO["enable_liberado"], False)
    def test_matriz_16_ordem(self):
        self.assertEqual(len(MODELO["matriz"]), 16)
        self.assertEqual([r["id"] for r in MODELO["matriz"]], [r[0] for r in MATRIZ])
    def test_presenca_null_toda_matriz(self):
        for r in MODELO["matriz"]:
            self.assertIsNone(r["presente"]); self.assertIsNone(r["fonte"])
            self.assertIsNone(r["tamanho_bytes"]); self.assertIsNone(r["nr_cpus_alocado"])
    def test_sem_alocacao_alegada_nem_executada(self):
        for r in MODELO["matriz"]:
            self.assertIs(r["alocacao_alegada"], False)
            self.assertIs(r["alocacao_executada"], False)
            self.assertIs(r["provado_rodin"], False)
        self.assertIs(PROIB["alocacao_alegada"], False)
        self.assertIsNone(PROIB["presenca_percpu"])
    def test_alocador_e_mascaras_null(self):
        a = MODELO["alocador"]
        for k in ("presente", "tipo", "first_chunk_bytes", "chunk_size_bytes",
                  "utilizacao_pct", "fragmentacao_pct"):
            self.assertIsNone(a[k])
        self.assertIsNone(MODELO["mascaras_cpu"]["nr_cpu_ids"])
        self.assertIsNone(MODELO["mascaras_cpu"]["online"])
        self.assertIsNone(MODELO["hotplug"]["cpuhp_presente"])
        self.assertIs(MODELO["coleta"]["executada"], False)
    def test_neg_authorizes_string(self):
        d = copy.deepcopy(MODELO); d["authorizes"] = "false"; self.assertTrue(run_modelo(d))
    def test_neg_flashable_zero(self):
        d = copy.deepcopy(MODELO); d["flashable"] = 0; self.assertTrue(run_modelo(d))
    def test_neg_prova_hw_bool(self):
        d = copy.deepcopy(MODELO); d["prova_hw"] = False; self.assertTrue(run_modelo(d))
    def test_neg_presenca_true_e_false(self):
        for v in (True, False):
            d = copy.deepcopy(MODELO); d["matriz"][0]["presente"] = v
            self.assertTrue(run_modelo(d))
    def test_neg_alocacao_alegada(self):
        d = copy.deepcopy(MODELO); d["matriz"][1]["alocacao_alegada"] = True
        self.assertTrue(run_modelo(d))
    def test_neg_tamanho_e_nr_cpus(self):
        d = copy.deepcopy(MODELO); d["matriz"][0]["tamanho_bytes"] = 4096
        self.assertTrue(run_modelo(d))
        d = copy.deepcopy(MODELO); d["mascaras_cpu"]["nr_cpu_ids"] = 8
        self.assertTrue(run_modelo(d))
    def test_neg_first_chunk_e_utilizacao(self):
        d = copy.deepcopy(MODELO); d["alocador"]["first_chunk_bytes"] = 65536
        self.assertTrue(run_modelo(d))
        d = copy.deepcopy(MODELO); d["alocador"]["utilizacao_pct"] = 42
        self.assertTrue(run_modelo(d))
    def test_neg_placar_inflado(self):
        d = copy.deepcopy(MODELO); d["placar"] = "55/190"; self.assertTrue(run_modelo(d))
    def test_neg_campo_extra_e_vazio(self):
        d = copy.deepcopy(MODELO); d["extra"] = 1; self.assertTrue(run_modelo(d))
        self.assertTrue(run_modelo({})); self.assertTrue(run_modelo([]))
    def test_neg_matriz_reordenada(self):
        d = copy.deepcopy(MODELO); d["matriz"].reverse(); self.assertTrue(run_modelo(d))
    def test_fixtures_todas_falham(self):
        fx = sorted((LANE / "fixtures").glob("*.json")); self.assertGreaterEqual(len(fx), 12)
        for f in fx:
            r = subprocess.run([sys.executable, "-B", str(LANE / "percpu16_checker.py"), str(f)],
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 1, f.name)
    def test_cli_pass_e_doc(self):
        r = subprocess.run([sys.executable, "-B", str(LANE / "percpu16_checker.py")],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("PASS_NO_GO_PERCPU16", r.stdout)
        doc = (ROOT / "docs/swarm/w16-73-percpu16.md").read_text()
        for s in ("NAO-FLASHABLE", "54/190", "authorizes=false",
                  "Sem alocacao alegada", "presente=null"):
            self.assertIn(s, doc)

if __name__ == "__main__":
    unittest.main()
