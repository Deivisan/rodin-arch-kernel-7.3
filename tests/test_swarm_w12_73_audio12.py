import copy, json, subprocess, sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
LAB = ROOT / "lab/swarm/w12-73-audio12"
sys.path.insert(0, str(LAB))
import audio12_checker as chk
import audio12_rotas_null as rn

MATRIZ = json.loads((LAB/"matriz.json").read_text())
PASS = json.loads((LAB/"fixtures/pass.json").read_text())

class TestAudio12(unittest.TestCase):
    def bloqueia(self, plano):
        v, b = chk.check(plano, MATRIZ)
        self.assertEqual(v, chk.BLOQUEADO); self.assertTrue(b)
    def mut(self, fn):
        p = copy.deepcopy(PASS); fn(p); return p

    def test_pass_teto(self):
        v, b = chk.check(copy.deepcopy(PASS), MATRIZ)
        self.assertEqual((v, b), (chk.TETO, []))
    def test_fixtures_fail_todas_bloqueiam(self):
        fails = sorted((LAB/"fixtures").glob("fail-*.json"))
        self.assertGreaterEqual(len(fails), 12)
        for f in fails:
            with self.subTest(f=f.name):
                self.bloqueia(json.loads(f.read_text()))
    def test_dl0_autorizado_bloqueia(self):
        self.bloqueia(self.mut(lambda p: p.update(autoriza_dl0=True)))
    def test_dl1_autorizado_bloqueia(self):
        self.bloqueia(self.mut(lambda p: p.update(autoriza_dl1=True)))
    def test_fs19xx_autorizado_bloqueia(self):
        self.bloqueia(self.mut(lambda p: p.update(autoriza_fs19xx=True)))
    def test_executar_zero_bloqueia(self):
        self.bloqueia(self.mut(lambda p: p.update(executar=0)))
    def test_authorizes_string_bloqueia(self):
        self.bloqueia(self.mut(lambda p: p.update(authorizes="false")))
    def test_flashable_bloqueia(self):
        self.bloqueia(self.mut(lambda p: p.update(flashable=True)))
    def test_hw_um_bloqueia(self):
        self.bloqueia(self.mut(lambda p: p.update(hw=1)))
    def test_dl1_promovido_bloqueia(self):
        self.bloqueia(self.mut(lambda p: p["dimensoes"][1].update(estado="desenho")))
    def test_risco_rebaixado_bloqueia(self):
        self.bloqueia(self.mut(lambda p: p["dimensoes"][0].update(risco="baixo")))
    def test_gate_afrouxado_bloqueia(self):
        self.bloqueia(self.mut(lambda p: p["dimensoes"][1].update(gate="livre")))
    def test_proibidos_sem_dl1_bloqueia(self):
        self.bloqueia(self.mut(lambda p: p.update(
            proibidos=[x for x in p["proibidos"] if x != "DL1"])))
    def test_campo_extra_bloqueia(self):
        self.bloqueia(self.mut(lambda p: p.update(taxa_hz=48000)))
    def test_comando_bloqueia(self):
        self.bloqueia(self.mut(lambda p: p["dimensoes"][3].update(criterio="rodar aplay")))
    def test_comando_separador_bloqueia(self):
        self.bloqueia(self.mut(lambda p: p["dimensoes"][3].update(criterio="rodar a.play")))
    def test_matriz_adulterada_bloqueia(self):
        m = copy.deepcopy(MATRIZ); m["dimensoes"][1]["estado"] = "desenho"
        v, b = chk.check(copy.deepcopy(PASS), m)
        self.assertEqual(v, chk.BLOQUEADO)
    def test_rota_null_declarada_ok_sem_autorizar(self):
        v, b = rn.avaliar_rota_null({"origem":"fe-desenho","destino":None,
            "dummy_declarado":True,"reivindica_sucesso":False,
            "reivindica_audivel":False,"fallback":None})
        self.assertEqual(b, []); self.assertIn("SEM_HARDWARE", v)
    def test_rota_null_fallback_dl1_bloqueia(self):
        v, b = rn.avaliar_rota_null({"origem":"fe","destino":None,
            "dummy_declarado":True,"reivindica_sucesso":False,
            "reivindica_audivel":False,"fallback":"DL1"})
        self.assertEqual(v, "BLOQUEADO_ROTA_NULL"); self.assertTrue(b)
    def test_rota_null_sucesso_fingido_bloqueia(self):
        v, b = rn.avaliar_rota_null({"origem":"fe","destino":None,
            "dummy_declarado":True,"reivindica_sucesso":True,
            "reivindica_audivel":False,"fallback":None})
        self.assertEqual(v, "BLOQUEADO_ROTA_NULL")
    def test_rota_null_destino_dl0_bloqueia(self):
        v, b = rn.avaliar_rota_null({"origem":"fe","destino":"DL0",
            "dummy_declarado":True,"reivindica_sucesso":False,
            "reivindica_audivel":False,"fallback":None})
        self.assertEqual(v, "BLOQUEADO_ROTA_NULL")
    def test_cli_pass_e_fail(self):
        r = subprocess.run([sys.executable, str(LAB/"audio12_checker.py"),
                            str(LAB/"fixtures/pass.json")], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0); self.assertIn(chk.TETO, r.stdout)
        r = subprocess.run([sys.executable, str(LAB/"audio12_checker.py"),
                            str(LAB/"fixtures/fail-autoriza_dl1.json")],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 1); self.assertIn(chk.BLOQUEADO, r.stdout)
    def test_cli_erro_leitura(self):
        r = subprocess.run([sys.executable, str(LAB/"audio12_checker.py"),
                            str(LAB/"nao-existe.json")], capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)

if __name__ == "__main__":
    unittest.main()
