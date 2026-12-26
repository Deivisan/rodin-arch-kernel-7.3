"""Lane w4-73-therm4: escala mC + escrita sysfs fechada, fail-closed (HW=0)."""
import copy
import importlib.util
import json
import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
LANE = ROOT / "lab" / "swarm" / "w4-73-therm4"
spec = importlib.util.spec_from_file_location(
    "check_escala_escrita", LANE / "check_escala_escrita.py")
checker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checker)


def load(p):
    return json.loads((LANE / p).read_text(encoding="utf-8"))


def codes(erros):
    return {e.split(":")[0] for e in erros}


class EscalaEscritaTest(unittest.TestCase):
    def setUp(self):
        self.base = load("atual-escala-fechada.json")

    def mut(self, fn):
        m = copy.deepcopy(self.base)
        fn(m)
        return checker.check(m)[0]

    def test_01_atual_pass_nao_flashable(self):
        erros, avisos = checker.check(self.base)
        self.assertEqual(erros, [])
        self.assertTrue(any("NAO-FLASHABLE" in a for a in avisos))
        self.assertTrue(any("delta=+6000mC" in a for a in avisos))
        self.assertTrue(any(a.startswith("ESCRITA_FECHADA") for a in avisos))

    def test_02_fixtures_negativas(self):
        esperado = {
            "fixtures/trip-em-celsius.json": "TEMP_EM_CELSIUS_SUSPEITA",
            "fixtures/crit-adotado-celsius.json": "CRIT_ADOTADO_SEM_PROVA",
            "fixtures/emul-temp-escrita.json": "ESCRITA_SYSFS_SEM_AUTORIZACAO",
            "fixtures/mode-governor-escrita.json": "ESCRITA_SYSFS_SEM_AUTORIZACAO",
            "fixtures/escala-fator-errado.json": "ESCALA_ERRADA",
            "fixtures/precisao-e-hyst-celsius.json": "PRECISAO_INVENTADA",
            "fixtures/delta-divergente.json": "DELTA_DIVERGENTE",
        }
        for fixture, code in esperado.items():
            with self.subTest(fixture=fixture):
                self.assertIn(code, codes(checker.check(load(fixture))[0]))

    def test_03_conversao_exata_sem_arredondar(self):
        self.assertEqual(checker.mc_para_celsius_exato(125000), 125)
        self.assertEqual(checker.mc_para_celsius_exato(119000), 119)
        self.assertIsNone(checker.mc_para_celsius_exato(119500))
        self.assertIsNone(checker.mc_para_celsius_exato(125.0))
        self.assertIsNone(checker.mc_para_celsius_exato(True))
        self.assertEqual(checker.celsius_para_mc(95), 95000)
        self.assertIsNone(checker.celsius_para_mc(95.0))

    def test_04_unidade_celsius_e_fator(self):
        self.assertIn("UNIDADE_SEM_CONVERSAO", codes(self.mut(
            lambda m: m["unidade"].update(simbolo="C"))))
        self.assertIn("ESCALA_ERRADA", codes(self.mut(
            lambda m: m["unidade"].update(fator_para_celsius=True))))
        self.assertIn("ARREDONDAMENTO_SEM_PROVA", codes(self.mut(
            lambda m: m["unidade"].update(arredondamento="floor"))))

    def test_05_tipos_estritos_bool_float_string(self):
        for valor in (95000.0, "95000", True, None):
            with self.subTest(valor=valor):
                self.assertIn("TIPO_INVALIDO", codes(self.mut(
                    lambda m, v=valor: m["zonas"][0]["trips_desenho"][1]
                    .update(temp_mc=v))))

    def test_06_crit_adotado_qualquer_valor(self):
        for valor in (125000, 119000, 122000, 60000):
            with self.subTest(valor=valor):
                self.assertIn("CRIT_ADOTADO_SEM_PROVA", codes(self.mut(
                    lambda m, v=valor: m["crit"].update(adotado_mc=v))))

    def test_07_delta_e_crit_divergentes(self):
        self.assertIn("DELTA_DIVERGENTE", codes(self.mut(
            lambda m: m["crit"].update(delta_mc=-6000))))
        self.assertIn("CRIT_DIVERGENTE", codes(self.mut(
            lambda m: m["crit"].update(vivo_mc=119))))
        self.assertIn("CRIT_DIVERGENTE", codes(self.mut(
            lambda m: m["zonas"][0]["trips_desenho"][3]
            .update(temp_mc=119000))))

    def test_08_escrita_sysfs_todos_campos(self):
        for campo, valor in (("mode", "enabled"), ("emul_temp_mc", 0),
                             ("trip_point_temp_mc", 95000),
                             ("cur_state", 1), ("governor", "bang_bang")):
            with self.subTest(campo=campo):
                self.assertIn("ESCRITA_SYSFS_SEM_AUTORIZACAO",
                              codes(self.mut(lambda m, c=campo, v=valor:
                                             m["escrita_sysfs"].update({c: v}))))
        self.assertIn("ESCRITA_SYSFS_SEM_AUTORIZACAO", codes(self.mut(
            lambda m: m["escrita_sysfs"].update(escrita_autorizada=True))))

    def test_09_flip_enable_status(self):
        self.assertIn("FLIP_NAO_AUTORIZADO", codes(self.mut(
            lambda m: m.update(lvts_status="okay"))))
        self.assertIn("FLIP_NAO_AUTORIZADO", codes(self.mut(
            lambda m: m["zonas"][0].update(status="okay"))))
        self.assertIn("FLIP_NAO_AUTORIZADO", codes(self.mut(
            lambda m: m["decisao"].update(flip=True))))
        self.assertIn("AUTHORIZES_FLIP", codes(self.mut(
            lambda m: m.update(authorizes_flip=True))))

    def test_10_histerese_overlap_e_zero(self):
        self.assertIn("HYST_OVERLAP", codes(self.mut(
            lambda m: m["zonas"][0]["trips_desenho"][1]
            .update(hysteresis_mc=20000))))  # release == active
        self.assertIn("HYST_ZERO_FLAPPING", codes(self.mut(
            lambda m: m["zonas"][0]["trips_desenho"][1]
            .update(hysteresis_mc=0))))
        self.assertIn("HYST_CRIT_INVALIDA", codes(self.mut(
            lambda m: m["zonas"][0]["trips_desenho"][3]
            .update(hysteresis_mc=2000))))

    def test_11_trip_sem_margem_e_fora_de_faixa(self):
        self.assertIn("TRIP_SEM_MARGEM_VIVO", codes(self.mut(
            lambda m: m["zonas"][0]["trips_desenho"][2]
            .update(temp_mc=115000))))
        self.assertIn("TEMP_FORA_DE_FAIXA", codes(self.mut(
            lambda m: m["zonas"][0]["trips_desenho"][2]
            .update(temp_mc=250000))))
        self.assertIn("TRIP_NAO_MONOTONICO", codes(self.mut(
            lambda m: m["zonas"][0]["trips_desenho"][2]
            .update(temp_mc=95000))))

    def test_12_schema_chaves_e_proibidas(self):
        self.assertIn("SCHEMA_INVALIDO", codes(self.mut(
            lambda m: m.update(extra=1))))
        self.assertIn("SCHEMA_INVALIDO", codes(self.mut(
            lambda m: m["unidade"].pop("simbolo"))))
        self.assertIn("CHAVE_PROIBIDA", codes(self.mut(
            lambda m: m["decisao"].update(command="echo 1"))))
        self.assertIn("ZONA_DUPLICADA", codes(self.mut(
            lambda m: m["zonas"][1].update(nome="cpu-thermal"))))
        self.assertIn("COOLING_MAP_NAO_AUTORIZADO", codes(self.mut(
            lambda m: m["zonas"][0].update(
                cooling_maps=[{"cooler": "futuro"}]))))

    def test_13_cli_exit_codes_e_json(self):
        exe = [sys.executable, "-B", str(LANE / "check_escala_escrita.py")]
        ok = subprocess.run(exe + [str(LANE / "atual-escala-fechada.json"),
                                   "--json"], capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
        out = json.loads(ok.stdout)
        self.assertEqual(out["status"], "PASS")
        self.assertIs(out["authorizes_flip"], False)
        self.assertTrue(out["flip_blockers"])
        bad = subprocess.run(exe + [str(LANE / "fixtures/emul-temp-escrita.json")],
                             capture_output=True, text=True)
        self.assertEqual(bad.returncode, 1)

    def test_14_entrada_ilegivel_exit2(self):
        exe = [sys.executable, "-B", str(LANE / "check_escala_escrita.py")]
        with tempfile.TemporaryDirectory() as td:
            for nome, conteudo in (
                    ("dup.json", '{"lane":"x","lane":"y"}'),
                    ("nan.json", '{"lane":NaN}'),
                    ("lixo.json", "nao-json")):
                p = pathlib.Path(td) / nome
                p.write_text(conteudo, encoding="utf-8")
                r = subprocess.run(exe + [str(p)],
                                   capture_output=True, text=True)
                self.assertEqual(r.returncode, 2, nome)


if __name__ == "__main__":
    unittest.main()
