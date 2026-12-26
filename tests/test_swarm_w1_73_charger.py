import importlib.util,json,pathlib,subprocess,sys,unittest
ROOT=pathlib.Path(__file__).resolve().parents[1]
LANE=ROOT/"lab/swarm/w1-73-charger"
spec=importlib.util.spec_from_file_location("check_charger",LANE/"check_charger.py")
mod=importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
class Charger73(unittest.TestCase):
 def test_bundle_pass_no_go(self): self.assertEqual(mod.check(mod.load_bundle()),[])
 def test_todos_docs_nao_flashable(self):
  for doc in mod.load_bundle().values():
   self.assertIs(doc["authorizes_load"],False); self.assertIs(doc["authorizes_flash"],False)
   self.assertIs(doc["flashable"],False); self.assertEqual(doc["rotulo"],"NAO-FLASHABLE")
   self.assertEqual(doc["veredito"],"NO_GO_LOAD"); self.assertEqual(doc["prova_hw"],0)
   self.assertEqual(doc["kernel"],"7.3"); self.assertEqual(doc["lane"],"w1-73-charger")
 def test_contagens(self):
  b=mod.load_bundle()
  self.assertEqual(len(b["matriz"]["gates"]),12); self.assertEqual(len(b["matriz"]["evidencias"]),5)
  self.assertEqual(len(b["matriz"]["celulas"]),60); self.assertEqual(len(b["estados"]["estados"]),12)
  self.assertEqual(len(b["limites"]["limites"]),10)
 def test_nada_observado_nem_permite(self):
  b=mod.load_bundle()
  self.assertTrue(all(not s["observado_em_hw"] and not s["permite_carga"] for s in b["estados"]["estados"]))
  self.assertEqual(b["estados"]["estado_atual"],"desconhecido")
  self.assertTrue(all(x["valor"] is None and not x["provado"] for x in b["limites"]["limites"]))
  self.assertTrue(all(c["status"]=="ausente" and not c["fecha_gate"] for c in b["matriz"]["celulas"]))
 def test_fixtures_todas_falham(self):
  fxs=sorted((LANE/"fixtures").glob("*.json")); self.assertGreaterEqual(len(fxs),12)
  for fx in fxs:
   d=json.loads(fx.read_text())
   self.assertIs(d["authorizes_load"],False); self.assertIs(d["authorizes_flash"],False)
   erros=mod.check(mod.apply_mutation(mod.load_bundle(),d["mutacao"]))
   self.assertIn(d["codigo_esperado"],erros,fx.name)
 def test_cli_pass_e_fixture(self):
  ok=subprocess.run([sys.executable,"-B",str(LANE/"check_charger.py")],capture_output=True,text=True)
  self.assertEqual(ok.returncode,0); self.assertIn("PASS_NO_GO",ok.stdout)
  self.assertIs(json.loads(ok.stdout)["authorizes_flash"],False)
  bad=subprocess.run([sys.executable,"-B",str(LANE/"check_charger.py"),"--fixture",str(LANE/"fixtures/autoriza-flash.json")],capture_output=True,text=True)
  self.assertEqual(bad.returncode,1); self.assertIs(json.loads(bad.stdout)["authorizes_load"],False)
if __name__=="__main__": unittest.main()
