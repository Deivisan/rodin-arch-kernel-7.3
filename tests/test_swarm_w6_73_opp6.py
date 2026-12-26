import copy, json, re, subprocess, sys, tempfile, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/w6-73-opp6"
sys.path.insert(0, str(LANE))
import opp6_check, opp6_model

def plano(): return json.loads((LANE / "plano.json").read_text())
def rc(data):
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump(data, f); name = f.name
    return subprocess.run([sys.executable, "-B", str(LANE / "opp6_check.py"), name],
                          capture_output=True, text=True).returncode

class Opp6(unittest.TestCase):
    def test_plano_pass(self): self.assertEqual(opp6_check.check(plano()), [])
    def test_run_sh(self):
        r = subprocess.run(["sh", str(LANE / "run.sh")], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
    def test_fixtures_negativas_12mais(self):
        fails = sorted((LANE / "fixtures").glob("fail-*.json"))
        self.assertGreaterEqual(len(fails), 12)
        for f in fails:
            self.assertNotEqual(rc(json.loads(f.read_text())), 0, f.name)
    def test_pass_fixture(self):
        self.assertEqual(rc(json.loads((LANE/"fixtures/pass.json").read_text())), 0)
    def test_endpoints_exatos(self):
        self.assertEqual(opp6_model.ENDPOINTS,
            {"policy0": (300,2100), "policy4": (400,3000), "policy7": (1000,3250)})
    def test_authorizes_false_exato(self):
        for v in (True, "false", 0, None):
            d = plano(); d["authorizes"] = v; self.assertTrue(opp6_check.check(d), v)
    def test_tensao_sempre_lacuna(self):
        for campo in ("tensao_uv", "opp_microvolt"):
            d = plano(); d["tensao_por_opp"][campo] = 800000
            self.assertTrue(opp6_check.check(d), campo)
    def test_amostra_admissivel_endpoints_only(self):
        d = plano(); d["amostras"][0].update(frequencias_mhz=[300, 2100],
            proveniencia="coleta-hw-readonly-6.6", sha256="a"*64)
        self.assertEqual(opp6_check.check(d), [])
    def test_amostra_sem_sha_rejeitada(self):
        d = plano(); d["amostras"][0].update(frequencias_mhz=[300, 2100],
            proveniencia="coleta-hw-readonly-6.6", sha256=None)
        self.assertTrue(opp6_check.check(d))
    def test_freq_float_bool_rejeitada(self):
        for v in ([300.0, 2100], [True, 2100]):
            d = plano(); d["amostras"][0].update(frequencias_mhz=v,
                proveniencia="coleta-hw-readonly-6.6", sha256="a"*64)
            self.assertTrue(opp6_check.check(d), v)
    def test_comando_escrita_rejeitado(self):
        d = plano(); d["coleta"]["comandos_permitidos"] = ["cat x > y"]
        self.assertTrue(opp6_check.check(d))
    def test_chave_extra_e_ausente(self):
        d = plano(); d["extra"] = 1; self.assertTrue(opp6_check.check(d))
        d = plano(); del d["bloqueios"]; self.assertTrue(opp6_check.check(d))
    def test_modulos_prefixo_unico(self):
        mods = [p.name for p in LANE.glob("*.py")]
        self.assertTrue(mods and all(m.startswith("opp6_") for m in mods), mods)
    def test_sem_ip_home_segredo_pyc(self):
        for p in list(LANE.rglob("*")) + [ROOT / "docs/swarm/w6-73-opp6.md", Path(__file__)]:
            if p.is_file():
                self.assertNotEqual(p.suffix, ".pyc", str(p))
                txt = p.read_text(errors="ignore")
                self.assertNotIn("/ho"+"me/", txt, str(p))
                self.assertIsNone(re.search(r"\b100\.\d+\.\d+\.\d+\b", txt), str(p))
    def test_doc_e_matriz(self):
        doc = (ROOT / "docs/swarm/w6-73-opp6.md").read_text()
        for s in ("NAO-FLASHABLE", "lacuna_sem_extrapolar", "300-2100",
                  "400-3000", "1000-3250", "authorizes=false"):
            self.assertIn(s, doc)
        m = json.loads((LANE / "matriz.json").read_text())
        self.assertEqual(m["hw_validado_pct"], 0); self.assertIs(m["authorizes"], False)

if __name__ == "__main__": unittest.main()
