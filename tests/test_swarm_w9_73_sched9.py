import copy,json,subprocess,sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
LANE=ROOT/"lab/swarm/w9-73-sched9"
sys.path.insert(0,str(LANE))
import sched9_checker as ck
MODELO=json.loads((LANE/"modelo-eas.json").read_text())
PROIB=json.loads((LANE/"proibicoes.json").read_text())
def run_modelo(d):
 ck.E.clear(); ck.check_modelo(copy.deepcopy(d)); return list(ck.E)
class Sched9(unittest.TestCase):
 def test_pass_modelo(self): self.assertEqual(run_modelo(MODELO),[])
 def test_pass_proibicoes(self):
  ck.E.clear(); ck.check_proib(copy.deepcopy(PROIB)); self.assertEqual(ck.E,[])
 def test_invariantes(self):
  self.assertIs(MODELO["authorizes"],False); self.assertIs(MODELO["flashable"],False)
  self.assertEqual(MODELO["prova_hw"],0); self.assertEqual(MODELO["placar"],"54/190")
  self.assertEqual(MODELO["rotulo"],"NAO-FLASHABLE"); self.assertEqual(MODELO["acoes_permitidas"],[])
 def test_capacidade_null_todos_clusters(self):
  for c in MODELO["clusters"]:
   self.assertIsNone(c["capacity_dmips_mhz"]); self.assertIsNone(c["capacity_ratio"])
   self.assertIsNone(c["dynamic_power_coeff"]); self.assertIsNone(c["idle_power_mw"])
 def test_clusters_endpoints_opp(self):
  got=[(c["id"],c["cpus"],c["freq_min_mhz"],c["freq_max_mhz"]) for c in MODELO["clusters"]]
  self.assertEqual(got,[("little",[0,1,2,3],300,2100),("big",[4,5,6],400,3000),("prime",[7],1000,3250)])
 def test_energy_model_desconhecido(self):
  em=MODELO["energy_model"]
  self.assertIsNone(em["presente"]); self.assertIsNone(em["eas_ativo"])
  self.assertIsNone(em["sched_energy_aware"]); self.assertIs(em["eas_afirmado"],False)
 def test_uclamp_nunca_aplicado(self):
  u=MODELO["uclamp"]
  self.assertIs(u["aplicado"],False); self.assertIs(u["afirmado_aplicado"],False)
  self.assertIsNone(u["min_pct"]); self.assertIsNone(u["max_pct"]); self.assertIsNone(u["presente"])
 def test_neg_authorizes_string(self):
  d=copy.deepcopy(MODELO); d["authorizes"]="false"; self.assertTrue(run_modelo(d))
 def test_neg_flashable_zero(self):
  d=copy.deepcopy(MODELO); d["flashable"]=0; self.assertTrue(run_modelo(d))
 def test_neg_prova_hw_bool(self):
  d=copy.deepcopy(MODELO); d["prova_hw"]=False; self.assertTrue(run_modelo(d))
 def test_neg_capacity_inventada(self):
  d=copy.deepcopy(MODELO); d["clusters"][0]["capacity_dmips_mhz"]=512; self.assertTrue(run_modelo(d))
 def test_neg_eas_ativo(self):
  d=copy.deepcopy(MODELO); d["energy_model"]["eas_ativo"]=True; self.assertTrue(run_modelo(d))
 def test_neg_uclamp_aplicado(self):
  d=copy.deepcopy(MODELO); d["uclamp"]["aplicado"]=True; self.assertTrue(run_modelo(d))
 def test_neg_uclamp_min(self):
  d=copy.deepcopy(MODELO); d["uclamp"]["min_pct"]=50; self.assertTrue(run_modelo(d))
 def test_neg_placar_inflado(self):
  d=copy.deepcopy(MODELO); d["placar"]="55/190"; self.assertTrue(run_modelo(d))
 def test_neg_campo_extra_e_vazio(self):
  d=copy.deepcopy(MODELO); d["extra"]=1; self.assertTrue(run_modelo(d))
  self.assertTrue(run_modelo({}))
 def test_fixtures_todas_falham(self):
  fx=sorted((LANE/"fixtures").glob("*.json")); self.assertGreaterEqual(len(fx),12)
  for f in fx:
   r=subprocess.run([sys.executable,"-B",str(LANE/"sched9_checker.py"),str(f)],capture_output=True,text=True)
   self.assertEqual(r.returncode,1,f.name)
 def test_cli_pass_e_doc(self):
  r=subprocess.run([sys.executable,"-B",str(LANE/"sched9_checker.py")],capture_output=True,text=True)
  self.assertEqual(r.returncode,0,r.stdout+r.stderr)
  doc=(ROOT/"docs/swarm/w9-73-sched9.md").read_text()
  for s in ("NAO-FLASHABLE","54/190","authorizes=false","uclamp"): self.assertIn(s,doc)
if __name__=="__main__": unittest.main()
