import copy, json, pathlib, subprocess, sys, unittest
ROOT = pathlib.Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/w4-73-cam4"
sys.path.insert(0, str(LANE))
import cam4_check
BASE = json.loads((LANE / "signals.json").read_text())
def mut(fn):
    d = copy.deepcopy(BASE); fn(d); return cam4_check.check(d)
class T(unittest.TestCase):
    def test_01_limpo(self): self.assertEqual(cam4_check.check(BASE), [])
    def test_02_fixtures_rejeitadas(self):
        fs = sorted((LANE / "fixtures").glob("fail_*.json"))
        self.assertGreaterEqual(len(fs), 12)
        for f in fs:
            self.assertTrue(cam4_check.check(json.loads(f.read_text())), f.name)
    def test_03_flashable_e_hw(self):
        self.assertTrue(mut(lambda d: d.update(flashable=True)))
        self.assertTrue(mut(lambda d: d.update(hw=1)))
        self.assertTrue(mut(lambda d: d.update(hw=False)))
        self.assertTrue(mut(lambda d: d.update(marker="FLASHABLE")))
    def test_04_autorizacoes(self):
        for k in ("authorizes_load", "authorizes_bind", "authorizes_capture",
                  "authorizes_power", "authorizes_signals",
                  "camera_hardware_ready", "pipeline_ready", "k05_pass"):
            self.assertTrue(mut(lambda d, k=k: d.update({k: True})), k)
    def test_05_bool_nao_exato(self):
        self.assertTrue(mut(lambda d: d.update(flashable=0)))
        self.assertTrue(mut(lambda d: d.update(authorizes_signals=0)))
    def test_06_todo_sinal_null_todos_sensores(self):
        for campo in cam4_check.SINAIS_NULL:
            for i in range(3):
                self.assertTrue(mut(lambda d, c=campo, i=i:
                    d["sensores_sinais"][i].update({c: "inventado"})), campo)
    def test_07_ancoras_w1(self):
        esp = [("wide", "0x10", "CSI2", None),
               ("front", "0x10", "CSI0", "i2c@11d10000"),
               ("ultrawide", "0x36", "CSI4", "i2c@11b70000")]
        got = [(s["papel"], s["reg"], s["csi"], s["i2c_parent"])
               for s in BASE["sensores_sinais"]]
        self.assertEqual(got, esp)
        for pai in ("i2c@11cb1000", "i2c@11f00000"):
            self.assertTrue(mut(lambda d, p=pai:
                d["sensores_sinais"][0].update(i2c_parent=p)), pai)
    def test_08_sensor_okay_ou_verificado_ou_removido(self):
        for i in range(3):
            self.assertTrue(mut(lambda d, i=i: d["sensores_sinais"][i].update(
                status_proposto="okay")), i)
            self.assertTrue(mut(lambda d, i=i: d["sensores_sinais"][i].update(
                sinais_estado="verificado_hw")), i)
        self.assertTrue(mut(lambda d: d["sensores_sinais"].pop()))
        self.assertTrue(mut(lambda d: d["sensores_sinais"].reverse()))
    def test_09_regras_sinais_agora(self):
        for k in ("alternar_gpio_autorizado_agora",
                  "ligar_mclk_autorizado_agora",
                  "toggle_reset_pwdn_autorizado_agora",
                  "ler_eeprom_autorizado_agora", "flash_no_piloto",
                  "af_vcm_no_piloto", "fechar_b1_nesta_lane"):
            self.assertTrue(mut(lambda d, k=k:
                d["regras_sinais"].update({k: True})), k)
        for k in ("ok_explicito_deivison_para_sinais",
                  "revisao_humana_obrigatoria"):
            self.assertTrue(mut(lambda d, k=k:
                d["regras_sinais"].update({k: False})), k)
    def test_10_vcm(self):
        self.assertTrue(mut(lambda d: d["vcm"].update(mover_no_piloto=True)))
        self.assertTrue(mut(lambda d: d["vcm"].update(estado="okay")))
        self.assertTrue(mut(lambda d: d["vcm"].update(gpio="gpio_x")))
        self.assertTrue(mut(lambda d: d["vcm"].update(reg="0x0d")))
    def test_11_flash_e_eeprom(self):
        self.assertTrue(mut(lambda d: d["flash_led"].update(usar_no_piloto=True)))
        self.assertTrue(mut(lambda d: d["flash_led"].update(gpio="gpio_x")))
        self.assertTrue(mut(lambda d: d["flash_led"].update(alimentacao="vbat")))
        self.assertTrue(mut(lambda d: d["eeprom"].update(ler_agora=True)))
        self.assertTrue(mut(lambda d: d["eeprom"].update(endereco="0x50")))
        self.assertTrue(mut(lambda d: d["eeprom"].update(estado="okay")))
    def test_12_bloqueador_fechado_ou_removido(self):
        for i in range(6):
            self.assertTrue(mut(lambda d, i=i:
                d["bloqueadores"][i].update(status="closed")), i)
        self.assertTrue(mut(lambda d: d["bloqueadores"].pop()))
    def test_13_proibida_removida(self):
        for p in ("inventar_gpio_reset_ou_pwdn",
                  "inventar_mclk_fonte_ou_frequencia",
                  "inventar_polaridade_ou_delay_de_sinal",
                  "alternar_gpio_agora", "ligar_mclk_agora",
                  "ler_eeprom_calibracao", "fixar_pai_wide_sem_s1",
                  "bind_probe_sensor"):
            self.assertTrue(mut(lambda d, p=p:
                                d["acoes_proibidas"].remove(p)), p)
    def test_14_chave_extra_ou_faltante(self):
        self.assertTrue(mut(lambda d: d.update(extra=1)))
        self.assertTrue(mut(lambda d: d.pop("eeprom")))
    def test_15_lane_e_schema(self):
        self.assertTrue(mut(lambda d: d.update(lane="w3-73-cam3")))
        self.assertTrue(mut(lambda d: d.update(kernel_alvo="linux-6.6")))
        self.assertTrue(mut(lambda d: d.update(
            schema="rodin-swarm-w3-73-cam3-power/1")))
    def test_16_nao_objeto_e_listas_curtas(self):
        self.assertTrue(cam4_check.check([]))
        self.assertTrue(cam4_check.check(None))
        self.assertTrue(mut(lambda d: d.update(nao_inventado=[])))
        self.assertTrue(mut(lambda d: d.update(base_fontes=[])))
        self.assertTrue(mut(lambda d: d.update(escopo="sem marker")))
    def test_17_cli_limpo_e_fixture(self):
        r = subprocess.run([sys.executable, "-B", str(LANE / "cam4_check.py")],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0); o = json.loads(r.stdout)
        self.assertEqual(o["verdict"], "SINAIS_CONTRATO_CONSISTENTE_B1_B6_ABERTOS")
        self.assertFalse(o["authorizes_signals"])
        self.assertFalse(o["authorizes_power"]); self.assertFalse(o["k05_pass"])
        r = subprocess.run([sys.executable, "-B", str(LANE / "cam4_check.py"),
                            str(LANE / "fixtures/fail_mclk_inventado.json")],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)
        self.assertEqual(json.loads(r.stdout)["verdict"], "REJECT")
    def test_18_cli_arquivo_inexistente_e_lixo(self):
        r = subprocess.run([sys.executable, "-B", str(LANE / "cam4_check.py"),
                            str(LANE / "nao_existe.json")],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)
    def test_19_docs_nao_flashable(self):
        doc = (ROOT / "docs/swarm/w4-73-cam4.md").read_text()
        for s in ("NAO-FLASHABLE", "B1", "MCLK", "K05", "sem push",
                  "authorizes_signals=false"):
            self.assertIn(s, doc)
if __name__ == "__main__":
    unittest.main()
