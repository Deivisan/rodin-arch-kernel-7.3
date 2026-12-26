import copy, importlib.util, json, subprocess, sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
LAB = ROOT / "lab/swarm/w3-73-opp3"
_s = importlib.util.spec_from_file_location("chk", LAB / "check_w3_73_opp3.py")
chk = importlib.util.module_from_spec(_s); _s.loader.exec_module(chk)
PLANO = json.loads((LAB / "plano.json").read_text())

def mut(fn):
    p = copy.deepcopy(PLANO); fn(p); return chk.check(p)

class Opp3(unittest.TestCase):
    def test_01_plano_pass_nao_flashable(self):
        self.assertEqual(chk.check(PLANO), [])
        self.assertIs(PLANO["flashable"], False)
        self.assertEqual(PLANO["hw_validado_pct"], 0)
    def test_02_fixtures_pass_e_fails(self):
        fx = sorted((LAB / "fixtures").glob("*.json"))
        self.assertGreaterEqual(len(fx), 13)
        for f in fx:
            erros = chk.check(json.loads(f.read_text()))
            self.assertEqual(erros == [], f.name == "pass.json", f.name)
    def test_03_bool_exato_rejeita_string_e_zero(self):
        self.assertTrue(mut(lambda p: p.update(authorizes="false")))
        self.assertTrue(mut(lambda p: p.update(flashable=0)))
        self.assertTrue(mut(lambda p: p.update(executar=1)))
    def test_04_int_exato_rejeita_bool_float(self):
        self.assertTrue(mut(lambda p: p.update(hw_validado_pct=False)))
        self.assertTrue(mut(lambda p: p.update(hw_validado_pct=0.0)))
        self.assertTrue(mut(lambda p: p["clusters"][0].update(teto_mhz=True)))
    def test_05_enable_e_dono_proibidos(self):
        self.assertTrue(mut(lambda p: p.update(enable_liberado=True)))
        self.assertTrue(mut(lambda p: p.update(dono_declarado="cpufreq-hw")))
        self.assertTrue(mut(lambda p: p.update(acoes_permitidas=["enable"])))
    def test_06_habilitar_uma_ou_duas_rotas(self):
        self.assertTrue(mut(lambda p: p["rotas"][1].update(habilitar=True)))
        self.assertTrue(mut(lambda p: [r.update(habilitar=True) for r in p["rotas"]]))
        self.assertTrue(mut(lambda p: p["rotas"][0].update(capaz_probe_hoje=True)))
    def test_07_config_dupla_rota_travada(self):
        self.assertTrue(mut(lambda p: p["rotas"][0].update(config="CONFIG_CPUFREQ_DT=n")))
        self.assertTrue(mut(lambda p: p.update(rotas=p["rotas"][::-1])))
        self.assertTrue(mut(lambda p: p.update(rotas=p["rotas"][:1])))
    def test_08_clusters_tetos_cpus_exatos(self):
        self.assertTrue(mut(lambda p: p["clusters"][2].update(teto_mhz=3300)))
        self.assertTrue(mut(lambda p: p["clusters"][1].update(cpus=[4,5,6,7])))
        self.assertTrue(mut(lambda p: p.update(clusters=p["clusters"][:2])))
    def test_09_tensao_lacuna_sem_extrapolar(self):
        self.assertTrue(mut(lambda p: p["clusters"][0].update(tensao_uv=800000)))
        self.assertTrue(mut(lambda p: p["clusters"][0].update(opp_microvolt=800000)))
        self.assertTrue(mut(lambda p: p["clusters"][0].update(tensao_estado="ok")))
    def test_10_opp_intermediario_inventado(self):
        self.assertTrue(mut(lambda p: p["clusters"][1].update(opp_intermediarios_mhz=[2000])))
    def test_11_gates_conjunto_e_donos(self):
        self.assertTrue(mut(lambda p: p.update(gates=p["gates"][:-1])))
        self.assertTrue(mut(lambda p: p["gates"].append(dict(p["gates"][0]))))
        self.assertTrue(mut(lambda p: p["gates"][0].update(donos=["cpufreq-dt"])))
    def test_12_gate_provado_ou_evidencia_inventada(self):
        self.assertTrue(mut(lambda p: p["gates"][0].update(provado=True, evidencia="x")))
        self.assertTrue(mut(lambda p: p["gates"][0].update(evidencia="x")))
    def test_13_chaves_extra_e_ausente(self):
        self.assertTrue(mut(lambda p: p.update(extra=1)))
        self.assertTrue(mut(lambda p: p.pop("bloqueios")))
        self.assertTrue(mut(lambda p: p["clusters"][0].update(extra=1)))
    def test_14_bloqueios_e_fontes(self):
        self.assertTrue(mut(lambda p: p.update(bloqueios=p["bloqueios"][::-1])))
        self.assertTrue(mut(lambda p: p.update(fontes=["/home/x/secret"])))
        self.assertTrue(mut(lambda p: p.update(fontes=p["fontes"]+["../x"])))
    def test_15_cli_pass_e_fail_rc(self):
        ok = subprocess.run([sys.executable,"-B",str(LAB/"check_w3_73_opp3.py")],
                            capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0, ok.stdout)
        bad = subprocess.run([sys.executable,"-B",str(LAB/"check_w3_73_opp3.py"),
                              str(LAB/"fixtures/fail-07-dono-duplo.json")],
                             capture_output=True, text=True)
        self.assertEqual(bad.returncode, 1)
    def test_16_matriz_sem_acoes(self):
        m = json.loads((LAB / "matriz.json").read_text())
        self.assertIs(m["flashable"], False)
        self.assertTrue(all(c["acoes_permitidas"] == [] for c in m["celulas"]))

if __name__ == "__main__":
    unittest.main()
