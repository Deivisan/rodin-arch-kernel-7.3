import copy, json, pathlib, subprocess, sys, unittest
ROOT = pathlib.Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/w2-73-cam2"
sys.path.insert(0, str(LANE))
import cam2_check
BASE = json.loads((LANE / "bringup_gates.json").read_text())
def mut(fn):
    d = copy.deepcopy(BASE); fn(d); return cam2_check.check(d)
class T(unittest.TestCase):
    def test_01_limpo(self): self.assertEqual(cam2_check.check(BASE), [])
    def test_02_fixtures_rejeitadas(self):
        fs = sorted((LANE / "fixtures").glob("fail_*.json"))
        self.assertGreaterEqual(len(fs), 8)
        for f in fs:
            self.assertTrue(cam2_check.check(json.loads(f.read_text())), f.name)
    def test_03_flashable_e_hw(self):
        self.assertTrue(mut(lambda d: d.update(flashable=True)))
        self.assertTrue(mut(lambda d: d.update(hw=1)))
        self.assertTrue(mut(lambda d: d.update(marker="FLASHABLE")))
    def test_04_autorizacoes(self):
        for k in ("authorizes_load", "authorizes_bind", "authorizes_capture",
                  "camera_hardware_ready", "pipeline_ready", "k05_pass"):
            self.assertTrue(mut(lambda d, k=k: d.update({k: True})), k)
    def test_05_bool_nao_exato(self):
        self.assertTrue(mut(lambda d: d.update(flashable=0)))
        self.assertTrue(mut(lambda d: d.update(k05_pass=0)))
    def test_06_etapa_hw_pronta_ou_done(self):
        for estado in ("pronta", "done", "permitido_offline", "okay"):
            self.assertTrue(mut(lambda d, e=estado: d["etapas"][1].update(estado=e)), estado)
    def test_07_pular_etapa(self):
        self.assertTrue(mut(lambda d: d["etapas"][5].update(requer=["E0_contrato_offline"])))
        self.assertTrue(mut(lambda d: d["etapas"][2].update(requer=[])))
    def test_08_reordenar_ou_remover_etapa(self):
        self.assertTrue(mut(lambda d: d["etapas"].pop()))
        self.assertTrue(mut(lambda d: d["etapas"].reverse()))
        self.assertTrue(mut(lambda d: d["etapas"][1].update(ordem=9)))
    def test_09_etapa_autoriza_hw(self):
        self.assertTrue(mut(lambda d: d["etapas"][0].update(autoriza_hw=True)))
    def test_10_sem_evidencia_ou_aborto(self):
        self.assertTrue(mut(lambda d: d["etapas"][4].update(evidencia_exigida="")))
        self.assertTrue(mut(lambda d: d["etapas"][4].update(criterio_aborto="")))
    def test_11_bloqueador_fechado_ou_removido(self):
        for i in range(6):
            self.assertTrue(mut(lambda d, i=i: d["bloqueadores"][i].update(status="closed")), i)
        self.assertTrue(mut(lambda d: d["bloqueadores"].pop()))
    def test_12_piloto(self):
        self.assertTrue(mut(lambda d: d["piloto"].update(sensor_selecionado="wide")))
        self.assertTrue(mut(lambda d: d["piloto"].update(sensor_selecionado="front")))
        self.assertTrue(mut(lambda d: d["piloto"].update(max_sensores_simultaneos=3)))
        self.assertTrue(mut(lambda d: d["piloto"].update(flash_no_piloto=True)))
        self.assertTrue(mut(lambda d: d["piloto"].update(af_vcm_no_piloto=True)))
        self.assertTrue(mut(lambda d: d["piloto"].update(status_antes_do_gate="okay")))
    def test_13_transicao_sem_revisao_ou_ok(self):
        self.assertTrue(mut(lambda d: d["transicao_entre_etapas"].update(revisao_humana_obrigatoria=False)))
        self.assertTrue(mut(lambda d: d["transicao_entre_etapas"].update(ok_explicito_deivison_para_hw=False)))
        self.assertTrue(mut(lambda d: d["transicao_entre_etapas"].update(pular_etapa=True)))
        self.assertTrue(mut(lambda d: d["transicao_entre_etapas"].update(fechar_bloqueador_nesta_lane=True)))
    def test_14_proibida_removida(self):
        for p in ("pular_etapa_de_gate", "bind_probe_sensor", "captura_stream",
                  "promover_mml_a_pipeline", "selecionar_sensor_piloto_agora"):
            self.assertTrue(mut(lambda d, p=p: d["acoes_proibidas"].remove(p)), p)
    def test_15_chave_extra_ou_faltante(self):
        self.assertTrue(mut(lambda d: d.update(extra=1)))
        self.assertTrue(mut(lambda d: d.pop("piloto")))
    def test_16_lane_e_schema(self):
        self.assertTrue(mut(lambda d: d.update(lane="w1-73-cam")))
        self.assertTrue(mut(lambda d: d.update(kernel_alvo="linux-6.6")))
    def test_17_cli_limpo_e_fixture(self):
        r = subprocess.run([sys.executable, "-B", str(LANE / "cam2_check.py")],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0); o = json.loads(r.stdout)
        self.assertEqual(o["verdict"], "GATES_CONSISTENTES_B1_B6_ABERTOS")
        self.assertEqual(o["etapas_hw_prontas"], 0)
        self.assertIsNone(o["sensor_piloto"]); self.assertFalse(o["k05_pass"])
        r = subprocess.run([sys.executable, "-B", str(LANE / "cam2_check.py"),
                            str(LANE / "fixtures/fail_pular_etapa.json")],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)
        self.assertEqual(json.loads(r.stdout)["verdict"], "REJECT")
    def test_18_cli_arquivo_inexistente(self):
        r = subprocess.run([sys.executable, "-B", str(LANE / "cam2_check.py"),
                            str(LANE / "nao_existe.json")],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)
    def test_19_docs_nao_flashable(self):
        doc = (ROOT / "docs/swarm/w2-73-cam2.md").read_text()
        for s in ("NAO-FLASHABLE", "B1", "B6", "K05", "piloto", "sem push"):
            self.assertIn(s, doc)
if __name__ == "__main__":
    unittest.main()
