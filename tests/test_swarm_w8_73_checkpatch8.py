import copy
import json
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/w8-73-checkpatch8"
sys.path.insert(0, str(LANE))
import checkpatch8_fingerprint as fp_mod
import checkpatch8_model as model
import checkpatch8_ratchet as ratchet

ACHADO = {
    "tipo": "TRAILING_WHITESPACE", "severidade": "WARNING",
    "path": "drivers/soc/mediatek/rodin-exemplo.c",
    "contexto": "int rodin_exemplo;", "linha": 10,
}


def claim_base():
    return {
        "lane": "w8-73-checkpatch8", "kernel": "7.3",
        "status": "NAO-FLASHABLE", "hw": 0, "authorizes": False,
        "baseline_estado": "sintetica_para_teste",
        "alega_baseline_real": False, "auto_atualiza_baseline": False,
        "data_referencia": "2026-12-26",
        "baseline": [copy.deepcopy(ACHADO)],
        "atual": [copy.deepcopy(ACHADO)], "waivers": [],
    }


class W873Checkpatch8(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bundle = model.load_bundle()

    def test_bundle_passa(self):
        self.assertEqual(model.check_bundle(self.bundle), [])

    def test_fixtures_19_negativas_3_pass(self):
        fx = sorted((LANE / "fixtures").glob("*.json"))
        self.assertGreaterEqual(len(fx), 15)
        negativas = 0
        for caminho in fx:
            claim = json.loads(caminho.read_text())
            if claim["espera"] == "fail":
                negativas += 1
            with self.subTest(caminho.name):
                self.assertEqual(
                    not ratchet.avaliar_ratchet(claim), claim["espera"] == "pass")
        self.assertGreaterEqual(negativas, 12)

    def test_fingerprint_ignora_linha_e_whitespace(self):
        a = dict(ACHADO, linha=999, contexto="  int   rodin_exemplo; ")
        self.assertEqual(fp_mod.fingerprint(a), fp_mod.fingerprint(ACHADO))

    def test_fingerprint_muda_com_severidade_e_path(self):
        self.assertNotEqual(
            fp_mod.fingerprint(dict(ACHADO, severidade="ERROR")),
            fp_mod.fingerprint(ACHADO))
        self.assertNotEqual(
            fp_mod.fingerprint(dict(ACHADO, path="drivers/outro.c")),
            fp_mod.fingerprint(ACHADO))

    def test_achado_linha_bool_e_negativa_falham(self):
        self.assertIn("LINHA_INVALIDA", fp_mod.validar_achado(dict(ACHADO, linha=True)))
        self.assertIn("LINHA_INVALIDA", fp_mod.validar_achado(dict(ACHADO, linha=-1)))
        self.assertIn("LINHA_INVALIDA", fp_mod.validar_achado(dict(ACHADO, linha=0)))

    def test_achado_path_absoluto_e_dotdot_falham(self):
        self.assertTrue(fp_mod.validar_achado(dict(ACHADO, path="/drivers/x.c")))
        self.assertTrue(fp_mod.validar_achado(dict(ACHADO, path="../x.c")))
        self.assertTrue(fp_mod.validar_achado(dict(ACHADO, path="")))

    def test_baseline_contagem_inventada_falha(self):
        b = copy.deepcopy(self.bundle)
        b["baseline"]["contagens"]["ERROR"] = 0
        self.assertTrue(model.check_bundle(b))

    def test_politica_vigente_sem_baseline_falha(self):
        b = copy.deepcopy(self.bundle)
        b["politica"]["vigente"] = True
        self.assertTrue(model.check_bundle(b))

    def test_waiver_ativo_ou_error_waivavel_falha(self):
        b = copy.deepcopy(self.bundle)
        b["waivers"]["waivers_ativos"] = [{"id": "x"}]
        self.assertTrue(model.check_bundle(b))
        b = copy.deepcopy(self.bundle)
        b["waivers"]["error_waivavel"] = True
        self.assertTrue(model.check_bundle(b))

    def test_authorizes_string_false_falha(self):
        b = copy.deepcopy(self.bundle)
        b["baseline"]["authorizes"] = "false"
        self.assertTrue(model.check_bundle(b))
        c = claim_base()
        c["authorizes"] = "false"
        self.assertIn("AUTHORIZES_NAO_FALSE", ratchet.avaliar_ratchet(c))

    def test_hw_bool_falha(self):
        c = claim_base()
        c["hw"] = False  # bool nao e int 0
        self.assertIn("HW_NAO_ZERO", ratchet.avaliar_ratchet(c))

    def test_novo_achado_bloqueia_e_melhoria_passa(self):
        c = claim_base()
        c["atual"].append(dict(ACHADO, tipo="SPACING", contexto="x=1;"))
        self.assertIn("NOVO_ACHADO_WARNING", ratchet.avaliar_ratchet(c))
        c = claim_base()
        c["atual"] = []
        self.assertEqual(ratchet.avaliar_ratchet(c), [])

    def test_downgrade_nao_e_melhoria(self):
        c = claim_base()
        c["baseline"] = [dict(ACHADO, severidade="ERROR")]
        self.assertIn("DOWNGRADE_ESCONDE_ACHADO", ratchet.avaliar_ratchet(c))

    def test_baseline_ausente_nao_aplica_ratchet(self):
        c = claim_base()
        c.update(baseline_estado="ausente", baseline=None, atual=[])
        self.assertIn("BASELINE_AUSENTE_RATCHET_NAO_APLICAVEL",
                      ratchet.avaliar_ratchet(c))

    def test_sintetica_como_real_e_auto_update_falham(self):
        c = claim_base()
        c["alega_baseline_real"] = True
        self.assertIn("BASELINE_SINTETICA_COMO_REAL", ratchet.avaliar_ratchet(c))
        c = claim_base()
        c["auto_atualiza_baseline"] = True
        self.assertIn("AUTO_UPDATE_BASELINE_PROIBIDO", ratchet.avaliar_ratchet(c))

    def test_waiver_valido_cobre_expirado_nao(self):
        novo = dict(ACHADO, tipo="SPACING", contexto="x=1;")
        waiver = {
            "id": "wv-1", "fingerprint": fp_mod.fingerprint(novo),
            "path": novo["path"], "severidade": "WARNING",
            "dono": "revisor", "justificativa": "sintetico",
            "expira_em": "2027-01-25",
        }
        c = claim_base()
        c["atual"].append(novo)
        c["waivers"] = [waiver]
        self.assertEqual(ratchet.avaliar_ratchet(c), [])
        c["waivers"] = [dict(waiver, expira_em="2026-12-01")]
        erros = ratchet.avaliar_ratchet(c)
        self.assertIn("WAIVER_EXPIRADO", erros)
        self.assertIn("NOVO_ACHADO_WARNING", erros)

    def test_duplicado_e_contagem_divergente_falham(self):
        c = claim_base()
        c["atual"].append(dict(ACHADO, linha=11))
        self.assertTrue(any("DUPLICADO" in e for e in ratchet.avaliar_ratchet(c)))
        c = claim_base()
        c["contagem_atual_declarada"] = 5
        self.assertIn("CONTAGEM_DECLARADA_DIVERGE", ratchet.avaliar_ratchet(c))

    def test_lane_kernel_divergentes_falham(self):
        c = claim_base()
        c["kernel"] = "6.6"
        self.assertIn("LANE_OU_KERNEL_DIVERGENTE", ratchet.avaliar_ratchet(c))


if __name__ == "__main__":
    unittest.main()
