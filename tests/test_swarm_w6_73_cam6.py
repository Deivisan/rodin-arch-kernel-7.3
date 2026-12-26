import copy, json, pathlib, subprocess, sys, unittest
ROOT = pathlib.Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/w6-73-cam6"
sys.path.insert(0, str(LANE))
import cam6_check
BASE = json.loads((LANE / "buffers.json").read_text())
def mut(fn):
    d = copy.deepcopy(BASE); fn(d); return cam6_check.check(d)
class T(unittest.TestCase):
    def test_01_limpo(self): self.assertEqual(cam6_check.check(BASE), [])
    def test_02_fixtures_rejeitadas(self):
        fs = sorted((LANE / "fixtures").glob("fail_*.json"))
        self.assertGreaterEqual(len(fs), 12)
        for f in fs:
            self.assertTrue(cam6_check.check(json.loads(f.read_text())), f.name)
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
                  "authorizes_buffers", "authorizes_dma",
                  "camera_hardware_ready", "pipeline_ready", "k05_pass"):
            self.assertTrue(mut(lambda d, k=k: d.update({k: True})), k)
    def test_05_bool_nao_exato(self):
        self.assertTrue(mut(lambda d: d.update(flashable=0)))
        self.assertTrue(mut(lambda d: d.update(authorizes_buffers=0)))
        self.assertTrue(mut(lambda d: d.update(authorizes="false")))
        self.assertTrue(mut(lambda d: d.update(authorizes_dma="false")))
    def test_06_todo_buffer_null_todos_sensores(self):
        for campo in cam6_check.BUFFERS_NULL:
            for i in range(3):
                self.assertTrue(mut(lambda d, c=campo, i=i:
                    d["sensores_buffers"][i].update({c: "inventado"})), campo)
    def test_07_ancoras_w1(self):
        esp = [("wide", "Sony IMX882", "0x10", "CSI2", None),
               ("front", "OmniVision OV20B", "0x10", "CSI0", "i2c@11d10000"),
               ("ultrawide", "SmartSens SC820CS", "0x36", "CSI4", "i2c@11b70000")]
        got = [(s["papel"], s["chip"], s["reg"], s["csi"], s["i2c_parent"])
               for s in BASE["sensores_buffers"]]
        self.assertEqual(got, esp)
        for pai in ("i2c@11cb1000", "i2c@11f00000"):
            self.assertTrue(mut(lambda d, p=pai:
                d["sensores_buffers"][0].update(i2c_parent=p)), pai)
    def test_08_sensor_okay_ou_verificado_ou_removido(self):
        for i in range(3):
            self.assertTrue(mut(lambda d, i=i: d["sensores_buffers"][i].update(
                status_proposto="okay")), i)
            self.assertTrue(mut(lambda d, i=i: d["sensores_buffers"][i].update(
                buffers_estado="verificado_hw")), i)
        self.assertTrue(mut(lambda d: d["sensores_buffers"].pop()))
        self.assertTrue(mut(lambda d: d["sensores_buffers"].reverse()))
    def test_09_regras_buffers_agora(self):
        for k in ("alocar_buffer_autorizado_agora",
                  "mapear_dma_autorizado_agora",
                  "compartilhar_dma_buf_autorizado_agora",
                  "assumir_buffer_igual_entre_sensores",
                  "zero_copy_assumido", "buffer_no_piloto",
                  "fechar_bloqueador_nesta_lane"):
            self.assertTrue(mut(lambda d, k=k:
                d["regras_buffers"].update({k: True})), k)
        for k in ("ok_explicito_deivison_para_buffers",
                  "revisao_humana_obrigatoria"):
            self.assertTrue(mut(lambda d, k=k:
                d["regras_buffers"].update({k: False})), k)
        self.assertTrue(mut(lambda d: d["regras_buffers"].update(
            status_antes_do_gate="okay")))
    def test_10_subsistema_memoria(self):
        for k, v in (("compatible", "mediatek,mt6899-camsys"),
                     ("reg", "0x0"), ("clocks", ["camsys"]),
                     ("iommu_compatible", "mediatek,iommu"),
                     ("num_dominios_iommu", 3), ("pool_global", "cma"),
                     ("estado", "okay"), ("mml_m2m_e_pipeline", True),
                     ("mml_buffer_e_buffer_camera", True)):
            self.assertTrue(mut(lambda d, k=k, v=v:
                d["subsistema_memoria"].update({k: v})), k)
    def test_11_bloqueador_fechado_ou_removido(self):
        for i in range(6):
            self.assertTrue(mut(lambda d, i=i:
                d["bloqueadores"][i].update(status="closed")), i)
        self.assertTrue(mut(lambda d: d["bloqueadores"].pop()))
    def test_12_proibida_removida(self):
        for p in ("inventar_num_ou_tamanho_buffer",
                  "inventar_iommu_domain_ou_endereco_dma",
                  "inventar_metadados_3a_ou_timestamp_fonte",
                  "alocar_buffer_agora", "mapear_dma_agora",
                  "assumir_zero_copy", "promover_buffer_mml_a_buffer_camera",
                  "bind_probe_sensor"):
            self.assertTrue(mut(lambda d, p=p:
                                d["acoes_proibidas"].remove(p)), p)
    def test_13_chave_extra_ou_faltante(self):
        self.assertTrue(mut(lambda d: d.update(extra=1)))
        self.assertTrue(mut(lambda d: d.pop("subsistema_memoria")))
    def test_14_lane_e_schema(self):
        self.assertTrue(mut(lambda d: d.update(lane="w5-73-cam5")))
        self.assertTrue(mut(lambda d: d.update(kernel_alvo="linux-6.6")))
        self.assertTrue(mut(lambda d: d.update(
            schema="rodin-swarm-w5-73-cam5-modes/1")))
    def test_15_nao_objeto_e_listas_curtas(self):
        self.assertTrue(cam6_check.check([]))
        self.assertTrue(cam6_check.check(None))
        self.assertTrue(cam6_check.check("false"))
        self.assertTrue(mut(lambda d: d.update(nao_inventado=[])))
        self.assertTrue(mut(lambda d: d.update(base_fontes=[])))
        self.assertTrue(mut(lambda d: d.update(escopo="sem marker")))
    def test_16_cli_limpo_e_fixture(self):
        r = subprocess.run([sys.executable, "-B", str(LANE / "cam6_check.py")],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0); o = json.loads(r.stdout)
        self.assertEqual(o["verdict"], "BUFFERS_CONTRATO_CONSISTENTE_B1_B6_ABERTOS")
        self.assertFalse(o["authorizes"]); self.assertFalse(o["authorizes_buffers"])
        self.assertFalse(o["authorizes_dma"])
        self.assertFalse(o["k05_pass"]); self.assertEqual(o["hw"], 0)
        r = subprocess.run([sys.executable, "-B", str(LANE / "cam6_check.py"),
                            str(LANE / "fixtures/fail_num_buffers_inventado.json")],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)
        self.assertEqual(json.loads(r.stdout)["verdict"], "REJECT")
    def test_17_cli_arquivo_inexistente_e_malformado(self):
        r = subprocess.run([sys.executable, "-B", str(LANE / "cam6_check.py"),
                            str(LANE / "nao_existe.json")],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)
    def test_18_docs_nao_flashable(self):
        doc = (ROOT / "docs/swarm/w6-73-cam6.md").read_text()
        for s in ("NAO-FLASHABLE", "B1", "B6", "IOMMU", "K05", "sem push",
                  "authorizes_buffers=false", "authorizes=false", "disabled"):
            self.assertIn(s, doc)
if __name__ == "__main__":
    unittest.main()
