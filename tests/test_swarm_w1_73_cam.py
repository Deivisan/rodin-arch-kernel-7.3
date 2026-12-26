import copy, json, pathlib, subprocess, sys, unittest
ROOT = pathlib.Path(__file__).resolve().parents[1]
LANE = ROOT/"lab/swarm/w1-73-cam"
sys.path.insert(0, str(LANE))
import cam_check
BASE = json.loads((LANE/"pipeline.json").read_text())
def mut(fn):
    d = copy.deepcopy(BASE); fn(d); return cam_check.check(d)
class T(unittest.TestCase):
    def test_01_limpo(self): self.assertEqual(cam_check.check(BASE), [])
    def test_02_fixtures_rejeitadas(self):
        fs = sorted((LANE/"fixtures").glob("fail_*.json")); self.assertGreaterEqual(len(fs), 8)
        for f in fs: self.assertTrue(cam_check.check(json.loads(f.read_text())), f.name)
    def test_03_flashable(self): self.assertTrue(mut(lambda d: d.update(flashable=True)))
    def test_04_hw(self): self.assertTrue(mut(lambda d: d.update(hw=1)))
    def test_05_autoriza_carga(self): self.assertTrue(mut(lambda d: d.update(authorizes_load=True)))
    def test_06_autoriza_bind_captura(self):
        self.assertTrue(mut(lambda d: d.update(authorizes_bind=True)))
        self.assertTrue(mut(lambda d: d.update(authorizes_capture=True)))
    def test_07_sensor_okay(self): self.assertTrue(mut(lambda d: d["sensores"][1].update(status_proposto="okay")))
    def test_08_afvdd_fora_do_wide(self): self.assertTrue(mut(lambda d: d["sensores"][1]["supplies"].append("afvdd")))
    def test_09_csi_trocado(self): self.assertTrue(mut(lambda d: d["sensores"][0].update(csi_port=0)))
    def test_10_hipotese_removida(self): self.assertTrue(mut(lambda d: d["b1"].update(hipoteses=d["b1"]["hipoteses"][:1])))
    def test_11_no_extra_inventado(self): self.assertTrue(mut(lambda d: d["nos_pipeline"].append(
        {"id":"isp_inventado","tipo":"isp","estado_73":"presente","compatible":"x,y","reg":"0x0"})))
    def test_12_ccu_presente(self): self.assertTrue(mut(lambda d: [n.update(estado_73="presente")
        for n in d["nos_pipeline"] if n["id"]=="ccu_mt6899"]))
    def test_13_aresta_extra_mml(self): self.assertTrue(mut(lambda d: d["arestas_esperadas"].append(
        {"de":"mml_m2m_66","para":"camsys_mt6899","estado":"esperada_nao_verificada","verificada_hw":False})))
    def test_14_aresta_removida(self): self.assertTrue(mut(lambda d: d["arestas_esperadas"].pop()))
    def test_15_proibida_removida(self): self.assertTrue(mut(lambda d: d["acoes_proibidas"].remove("bind_probe_sensor")))
    def test_16_chave_extra_top(self): self.assertTrue(mut(lambda d: d.update(extra=1)))
    def test_17_cli_limpo_e_fixture(self):
        r = subprocess.run([sys.executable,"-B",str(LANE/"cam_check.py")],capture_output=True,text=True)
        self.assertEqual(r.returncode,0); o=json.loads(r.stdout)
        self.assertEqual(o["verdict"],"PIPELINE_CONTRATO_CONSISTENTE_B1_B6_ABERTOS")
        self.assertFalse(o["b1_closed"]); self.assertIsNone(o["selected_parent"]); self.assertFalse(o["k05_pass"])
        r = subprocess.run([sys.executable,"-B",str(LANE/"cam_check.py"),
            str(LANE/"fixtures/fail_seninf_inventado.json")],capture_output=True,text=True)
        self.assertEqual(r.returncode,2)
    def test_18_docs_nao_flashable(self):
        doc = (ROOT/"docs/swarm/w1-73-cam.md").read_text()
        for s in ["NAO-FLASHABLE","B1","B4","seninf","K05"]: self.assertIn(s,doc)
if __name__ == "__main__": unittest.main()
