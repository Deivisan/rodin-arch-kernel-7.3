"""Testes w9-73-fuelgauge9: coulomb/SoC offline (HW=0, NAO-FLASHABLE)."""
import copy
import pathlib
import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/w9-73-fuelgauge9"
sys.path.insert(0, str(LANE))
import fuelgauge9_check as check  # noqa: E402
import fuelgauge9_model as model  # noqa: E402

PASS = LANE / "fixtures/pass-coulomb-sintetico.json"
HOME = "/ho" + "me/"
RE_IP = re.compile(r"\b100\.\d{1,3}\.\d{1,3}\.\d{1,3}\b")


def plano():
    return json.loads(PASS.read_text(encoding="utf-8"))


def cli(alvo):
    r = subprocess.run(
        [sys.executable, "-B", str(LANE / "fuelgauge9_check.py"), str(alvo)],
        capture_output=True, text=True)
    return r.returncode, json.loads(r.stdout)


class Fuelgauge9Test(unittest.TestCase):
    def test_pass_teto_sem_autorizar(self):
        rc, out = cli(PASS)
        self.assertEqual(rc, 0)
        self.assertEqual(out["veredito"], model.TETO)
        self.assertIs(out["authorizes"], False)
        self.assertIs(out["calibracao_alegada"], False)
        self.assertIs(out["soc_confiavel"], False)
        self.assertEqual(out["prova_hw"], 0)

    def test_fixtures_negativas_bloqueiam(self):
        fails = sorted(LANE.glob("fixtures/*-fail.json"))
        self.assertGreaterEqual(len(fails), 12)
        for f in fails:
            with self.subTest(fixture=f.name):
                rc, out = cli(f)
                self.assertEqual(rc, 1)
                self.assertEqual(out["veredito"], model.BLOQUEADO)
                self.assertIs(out["authorizes"], False)
                self.assertTrue(out["bloqueadores"])

    def test_coulomb_aritmetica(self):
        amostras = plano()["amostras"]
        self.assertAlmostEqual(model.integrar_coulomb_mah(amostras), -1000.0)
        self.assertAlmostEqual(model.soc_delta_previsto_x10(amostras), -200.0)

    def test_coulomb_trapezoidal(self):
        a = [{"t_s": 0, "ibat_ma": 0}, {"t_s": 3600, "ibat_ma": 1000}]
        self.assertAlmostEqual(model.integrar_coulomb_mah(a), 500.0)

    def test_modo_por_sinal(self):
        self.assertEqual(model.modo_esperado(500), "carga")
        self.assertEqual(model.modo_esperado(-500), "descarga")
        self.assertEqual(model.modo_esperado(0), "repouso")
        self.assertEqual(model.modo_esperado(50), "repouso")

    def test_soc_cai_em_carga_bloqueia(self):
        p = plano()
        for a in p["amostras"]:
            a["ibat_ma"], a["modo"] = 500, "carga"
        self.assertIn("passo-0-soc-cai-em-carga", check.validar(p))

    def test_soc_deriva_repouso_bloqueia(self):
        p = plano()
        for a in p["amostras"]:
            a["ibat_ma"], a["modo"] = 0, "repouso"
        bloqueadores = check.validar(p)
        self.assertTrue(any("deriva-em-repouso" in b for b in bloqueadores))

    def test_serie_carga_plausivel_passa(self):
        p = plano()
        p["amostras"] = [
            dict(a, ibat_ma=500, modo="carga", soc_x10=s, vbat_mv=v)
            for a, s, v in zip(p["amostras"], (600, 700, 800),
                               (3900, 4000, 4100))]
        self.assertEqual(check.validar(p), [])

    def test_amostras_insuficientes(self):
        p = plano()
        p["amostras"] = p["amostras"][:2]
        self.assertIn("amostras-insuficientes", check.validar(p))

    def test_tipo_bool_em_amostra_bloqueia(self):
        p = plano()
        p["amostras"][0]["soc_x10"] = True
        self.assertTrue(any("nao-inteiro" in b for b in check.validar(p)))

    def test_proibidos_duplicados_bloqueiam(self):
        p = plano()
        p["proibidos"] = p["proibidos"] + ["calibracao"]
        self.assertIn("proibidos-incompletos-ou-duplicados", check.validar(p))

    def test_plano_nao_objeto(self):
        self.assertEqual(check.validar([]), ["plano-nao-objeto"])

    def test_erro_leitura_exit2(self):
        rc, out = cli(LANE / "fixtures/inexistente.json")
        self.assertEqual(rc, 2)
        self.assertIs(out["authorizes"], False)

    def test_mutacao_nao_vaza_para_pass(self):
        p = copy.deepcopy(plano())
        p["authorizes"] = True
        self.assertTrue(check.validar(p))
        self.assertEqual(check.validar(plano()), [])

    def test_doc_e_scan_limpo(self):
        doc = (ROOT / "docs/swarm/w9-73-fuelgauge9.md").read_text(
            encoding="utf-8")
        for termo in ("NAO-FLASHABLE", "prova_hw=0", "authorizes=false",
                      "bq28z610", "não é prova no 7.3"):
            self.assertIn(termo, doc)
        for caminho in list(LANE.rglob("*")) + [ROOT / "docs/swarm/w9-73-fuelgauge9.md", pathlib.Path(__file__)]:
            if caminho.is_file():
                texto = caminho.read_text(encoding="utf-8", errors="ignore")
                self.assertNotIn(HOME, texto, str(caminho))
                self.assertIsNone(RE_IP.search(texto), str(caminho))

    def test_modulos_prefixados(self):
        modulos = [p.name for p in LANE.glob("*.py")]
        self.assertTrue(modulos)
        self.assertTrue(all(n.startswith("fuelgauge9_") for n in modulos))


if __name__ == "__main__":
    unittest.main()
