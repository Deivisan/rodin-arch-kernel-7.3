import copy, json, pathlib, subprocess, sys, unittest
ROOT = pathlib.Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/w3-73-cam3"
sys.path.insert(0, str(LANE))
import cam3_check
BASE = json.loads((LANE / "power.json").read_text())
def mut(fn):
    d = copy.deepcopy(BASE); fn(d); return cam3_check.check(d)
class T(unittest.TestCase):
    def test_01_limpo(self): self.assertEqual(cam3_check.check(BASE), [])
    def test_02_fixtures_rejeitadas(self):
        fs = sorted((LANE / "fixtures").glob("fail_*.json"))
        self.assertGreaterEqual(len(fs), 12)
        for f in fs:
            self.assertTrue(cam3_check.check(json.loads(f.read_text())), f.name)
    def test_03_flashable_e_hw(self):
        self.assertTrue(mut(lambda d: d.update(flashable=True)))
        self.assertTrue(mut(lambda d: d.update(hw=1)))
        self.assertTrue(mut(lambda d: d.update(marker="FLASHABLE")))
    def test_04_autorizacoes(self):
        for k in ("authorizes_load", "authorizes_bind", "authorizes_capture",
                  "authorizes_power", "camera_hardware_ready",
                  "pipeline_ready", "k05_pass"):
            self.assertTrue(mut(lambda d, k=k: d.update({k: True})), k)
    def test_05_bool_nao_exato(self):
        self.assertTrue(mut(lambda d: d.update(flashable=0)))
        self.assertTrue(mut(lambda d: d.update(authorizes_power=0)))
    def test_06_trilho_inventado(self):
        for campo in ("tensao_v", "corrente_max_a", "regulador_fonte"):
            self.assertTrue(mut(lambda d, c=campo:
                                d["trilhos"][0].update({c: 1})), campo)
    def test_07_ordem_e_tempos_inventados(self):
        for campo in ("ordem_power_up", "ordem_power_down",
                      "tempos_power_up", "tempos_power_down"):
            for i in range(3):
                self.assertTrue(mut(lambda d, c=campo, i=i:
                    d["sensores_alimentacao"][i].update({c: ["dvdd"]})), campo)
    def test_08_afvdd_exclusivo_wide(self):
        self.assertIn("afvdd", BASE["sensores_alimentacao"][0]["supplies"])
        for i in (1, 2):
            self.assertTrue(mut(lambda d, i=i:
                d["sensores_alimentacao"][i]["supplies"].append("afvdd")), i)
        self.assertTrue(mut(lambda d:
            d["sensores_alimentacao"][0]["supplies"].remove("afvdd")))
    def test_09_consumidores_inconsistentes(self):
        self.assertTrue(mut(lambda d:
            d["trilhos"][3].update(consumidores=["wide", "front"])))
        self.assertTrue(mut(lambda d: d["trilhos"].pop()))
        self.assertTrue(mut(lambda d: d["trilhos"].reverse()))
    def test_10_wl2866d(self):
        self.assertTrue(mut(lambda d: d["wl2866d"].update(
            energizacao_simultanea_wide_front_permitida=True)))
        self.assertTrue(mut(lambda d: d["wl2866d"].update(
            trilho_atribuido="avdd")))
        for rel in ("independente", "compartilhado"):
            self.assertTrue(mut(lambda d, r=rel:
                d["wl2866d"].update(relacao_ultrawide=r)), rel)
        self.assertTrue(mut(lambda d: d["wl2866d"].update(
            compartilhado_entre=["wide"])))
        self.assertTrue(mut(lambda d: d["wl2866d"].update(status="closed")))
    def test_11_regras_energizacao(self):
        self.assertTrue(mut(lambda d: d["regras_energizacao"].update(
            sensores_energizados_autorizados_agora=1)))
        self.assertTrue(mut(lambda d: d["regras_energizacao"].update(
            teto_futuro_piloto_sensores_simultaneos=3)))
        self.assertTrue(mut(lambda d: d["regras_energizacao"].update(
            wide_e_front_simultaneos=True)))
        self.assertTrue(mut(lambda d: d["regras_energizacao"].update(
            tres_sensores_simultaneos=True)))
        self.assertTrue(mut(lambda d: d["regras_energizacao"].update(
            flash_no_piloto=True)))
        self.assertTrue(mut(lambda d: d["regras_energizacao"].update(
            fechar_b6_nesta_lane=True)))
        self.assertTrue(mut(lambda d: d["regras_energizacao"].update(
            ok_explicito_deivison_para_energizar=False)))
    def test_12_vcm(self):
        self.assertTrue(mut(lambda d: d["vcm"].update(mover_no_piloto=True)))
        self.assertTrue(mut(lambda d: d["vcm"].update(estado="okay")))
        self.assertTrue(mut(lambda d: d["vcm"].update(alimentacao="afvdd")))
        self.assertTrue(mut(lambda d: d["vcm"].update(relacao_com_afvdd="afvdd")))
    def test_13_bloqueador_fechado_ou_removido(self):
        for i in range(6):
            self.assertTrue(mut(lambda d, i=i:
                d["bloqueadores"][i].update(status="closed")), i)
        self.assertTrue(mut(lambda d: d["bloqueadores"].pop()))
    def test_14_sensor_okay_ou_removido(self):
        for i in range(3):
            self.assertTrue(mut(lambda d, i=i:
                d["sensores_alimentacao"][i].update(
                    status_proposto="okay")), i)
        self.assertTrue(mut(lambda d: d["sensores_alimentacao"].pop()))
    def test_15_proibida_removida(self):
        for p in ("energizar_sensor_agora",
                  "energizar_wide_e_front_simultaneo",
                  "inventar_tensao_ou_corrente_de_trilho",
                  "atribuir_wl2866d_a_trilho_sem_fonte",
                  "assumir_ultrawide_independente_do_wl2866d",
                  "fechar_b6_nesta_lane", "bind_probe_sensor"):
            self.assertTrue(mut(lambda d, p=p:
                                d["acoes_proibidas"].remove(p)), p)
    def test_16_chave_extra_ou_faltante(self):
        self.assertTrue(mut(lambda d: d.update(extra=1)))
        self.assertTrue(mut(lambda d: d.pop("wl2866d")))
    def test_17_lane_e_schema(self):
        self.assertTrue(mut(lambda d: d.update(lane="w2-73-cam2")))
        self.assertTrue(mut(lambda d: d.update(kernel_alvo="linux-6.6")))
    def test_18_cli_limpo_e_fixture(self):
        r = subprocess.run([sys.executable, "-B", str(LANE / "cam3_check.py")],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0); o = json.loads(r.stdout)
        self.assertEqual(o["verdict"],
                         "ALIMENTACAO_CONTRATO_CONSISTENTE_B6_ABERTO")
        self.assertEqual(o["sensores_energizados_autorizados_agora"], 0)
        self.assertFalse(o["wide_front_simultaneos"])
        self.assertFalse(o["authorizes_power"]); self.assertFalse(o["k05_pass"])
        r = subprocess.run([sys.executable, "-B", str(LANE / "cam3_check.py"),
                            str(LANE / "fixtures/fail_wide_front_simultaneo.json")],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)
        self.assertEqual(json.loads(r.stdout)["verdict"], "REJECT")
    def test_19_cli_arquivo_inexistente(self):
        r = subprocess.run([sys.executable, "-B", str(LANE / "cam3_check.py"),
                            str(LANE / "nao_existe.json")],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)
    def test_20_docs_nao_flashable(self):
        doc = (ROOT / "docs/swarm/w3-73-cam3.md").read_text()
        for s in ("NAO-FLASHABLE", "B6", "WL2866D", "K05", "sem push",
                  "authorizes_power=false"):
            self.assertIn(s, doc)
if __name__ == "__main__":
    unittest.main()
