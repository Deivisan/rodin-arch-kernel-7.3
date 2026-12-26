import copy, json, pathlib, subprocess, sys, unittest
ROOT = pathlib.Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/w5-73-cam5"
sys.path.insert(0, str(LANE))
import cam5_check
BASE = json.loads((LANE / "modes.json").read_text())
def mut(fn):
    d = copy.deepcopy(BASE); fn(d); return cam5_check.check(d)
class T(unittest.TestCase):
    def test_01_limpo(self): self.assertEqual(cam5_check.check(BASE), [])
    def test_02_fixtures_rejeitadas(self):
        fs = sorted((LANE / "fixtures").glob("fail_*.json"))
        self.assertGreaterEqual(len(fs), 12)
        for f in fs:
            self.assertTrue(cam5_check.check(json.loads(f.read_text())), f.name)
    def test_03_flashable_e_hw(self):
        self.assertTrue(mut(lambda d: d.update(flashable=True)))
        self.assertTrue(mut(lambda d: d.update(hw=1)))
        self.assertTrue(mut(lambda d: d.update(hw=False)))
        self.assertTrue(mut(lambda d: d.update(hw="0")))
        self.assertTrue(mut(lambda d: d.update(marker="FLASHABLE")))
    def test_04_autorizacoes(self):
        for k in ("authorizes", "authorizes_load", "authorizes_bind",
                  "authorizes_capture", "authorizes_power",
                  "authorizes_signals", "authorizes_modes",
                  "camera_hardware_ready", "pipeline_ready", "k05_pass"):
            self.assertTrue(mut(lambda d, k=k: d.update({k: True})), k)
    def test_05_bool_nao_exato(self):
        self.assertTrue(mut(lambda d: d.update(flashable=0)))
        self.assertTrue(mut(lambda d: d.update(authorizes_modes=0)))
        self.assertTrue(mut(lambda d: d.update(authorizes="false")))
    def test_06_todo_modo_null_todos_sensores(self):
        for campo in cam5_check.MODOS_NULL:
            for i in range(3):
                self.assertTrue(mut(lambda d, c=campo, i=i:
                    d["sensores_modos"][i].update({c: "inventado"})), campo)
    def test_07_ancoras_w1(self):
        esp = [("wide", "Sony IMX882", "0x10", "CSI2", None),
               ("front", "OmniVision OV20B", "0x10", "CSI0", "i2c@11d10000"),
               ("ultrawide", "SmartSens SC820CS", "0x36", "CSI4", "i2c@11b70000")]
        got = [(s["papel"], s["chip"], s["reg"], s["csi"], s["i2c_parent"])
               for s in BASE["sensores_modos"]]
        self.assertEqual(got, esp)
        for pai in ("i2c@11cb1000", "i2c@11f00000"):
            self.assertTrue(mut(lambda d, p=pai:
                d["sensores_modos"][0].update(i2c_parent=p)), pai)
    def test_08_sensor_okay_ou_verificado_ou_removido(self):
        for i in range(3):
            self.assertTrue(mut(lambda d, i=i: d["sensores_modos"][i].update(
                status_proposto="okay")), i)
            self.assertTrue(mut(lambda d, i=i: d["sensores_modos"][i].update(
                modos_estado="verificado_hw")), i)
        self.assertTrue(mut(lambda d: d["sensores_modos"].pop()))
        self.assertTrue(mut(lambda d: d["sensores_modos"].reverse()))
    def test_09_regras_modos_agora(self):
        for k in ("declarar_modo_autorizado_agora",
                  "configurar_phy_autorizado_agora",
                  "assumir_modo_igual_entre_sensores", "modo_no_piloto",
                  "fechar_bloqueador_nesta_lane"):
            self.assertTrue(mut(lambda d, k=k:
                d["regras_modos"].update({k: True})), k)
        for k in ("ok_explicito_deivison_para_modos",
                  "revisao_humana_obrigatoria"):
            self.assertTrue(mut(lambda d, k=k:
                d["regras_modos"].update({k: False})), k)
        self.assertTrue(mut(lambda d: d["regras_modos"].update(
            status_antes_do_gate="okay")))
    def test_10_receptor_seninf(self):
        for k, v in (("compatible", "mediatek,mt6899-seninf"),
                     ("reg", "0x0"), ("clocks", ["seninf"]),
                     ("num_portas_phy", 5), ("phy_por_porta", {}),
                     ("estado", "okay"), ("mml_m2m_e_pipeline", True)):
            self.assertTrue(mut(lambda d, k=k, v=v:
                d["receptor_seninf"].update({k: v})), k)
    def test_11_bloqueador_fechado_ou_removido(self):
        for i in range(6):
            self.assertTrue(mut(lambda d, i=i:
                d["bloqueadores"][i].update(status="closed")), i)
        self.assertTrue(mut(lambda d: d["bloqueadores"].pop()))
    def test_12_proibida_removida(self):
        for p in ("inventar_phy_tipo_ou_num_lanes",
                  "inventar_resolucao_ou_fps",
                  "inventar_pixel_format_ou_bayer",
                  "declarar_modo_agora", "configurar_phy_agora",
                  "assumir_modo_igual_entre_sensores",
                  "promover_mml_m2m_a_pipeline", "bind_probe_sensor"):
            self.assertTrue(mut(lambda d, p=p:
                                d["acoes_proibidas"].remove(p)), p)
    def test_13_chave_extra_ou_faltante(self):
        self.assertTrue(mut(lambda d: d.update(extra=1)))
        self.assertTrue(mut(lambda d: d.pop("receptor_seninf")))
    def test_14_lane_e_schema(self):
        self.assertTrue(mut(lambda d: d.update(lane="w4-73-cam4")))
        self.assertTrue(mut(lambda d: d.update(kernel_alvo="linux-6.6")))
        self.assertTrue(mut(lambda d: d.update(
            schema="rodin-swarm-w4-73-cam4-signals/1")))
    def test_15_nao_objeto_e_listas_curtas(self):
        self.assertTrue(cam5_check.check([]))
        self.assertTrue(cam5_check.check(None))
        self.assertTrue(cam5_check.check("false"))
        self.assertTrue(mut(lambda d: d.update(nao_inventado=[])))
        self.assertTrue(mut(lambda d: d.update(base_fontes=[])))
        self.assertTrue(mut(lambda d: d.update(escopo="sem marker")))
    def test_16_cli_limpo_e_fixture(self):
        r = subprocess.run([sys.executable, "-B", str(LANE / "cam5_check.py")],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0); o = json.loads(r.stdout)
        self.assertEqual(o["verdict"], "MODOS_CONTRATO_CONSISTENTE_B1_B6_ABERTOS")
        self.assertFalse(o["authorizes"]); self.assertFalse(o["authorizes_modes"])
        self.assertFalse(o["k05_pass"]); self.assertEqual(o["hw"], 0)
        r = subprocess.run([sys.executable, "-B", str(LANE / "cam5_check.py"),
                            str(LANE / "fixtures/fail_num_lanes_inventado.json")],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)
        self.assertEqual(json.loads(r.stdout)["verdict"], "REJECT")
    def test_17_cli_arquivo_inexistente(self):
        r = subprocess.run([sys.executable, "-B", str(LANE / "cam5_check.py"),
                            str(LANE / "nao_existe.json")],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)
    def test_18_docs_nao_flashable(self):
        doc = (ROOT / "docs/swarm/w5-73-cam5.md").read_text()
        for s in ("NAO-FLASHABLE", "B1", "B6", "CSI-2", "K05", "sem push",
                  "authorizes_modes=false", "disabled"):
            self.assertIn(s, doc)
if __name__ == "__main__":
    unittest.main()
