"""Testes w10-73-hwmon10: desenho hwmon, cooling-maps=0.

NAO-FLASHABLE, HW=0, authorizes=false sempre; nenhum cooler
inventado. So le arquivos da propria lane (scan so lane).
"""
import copy
import json
import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/w10-73-hwmon10"
DOC = ROOT / "docs/swarm/w10-73-hwmon10.md"
sys.path.insert(0, str(LANE))
import hwmon10_checker as checker  # noqa: E402
import hwmon10_matrix as matrix  # noqa: E402


def atual():
    return json.loads((LANE / "atual-hwmon-desenho.json").read_text())


def codigos(erros):
    return {e.split(":")[0] for e in erros}


class TestHwmon10(unittest.TestCase):
    def test_atual_passa_sem_autorizar(self):
        erros, avisos = checker.check(atual())
        self.assertEqual(erros, [])
        self.assertTrue(any("cooling-maps=0" in a for a in avisos))
        self.assertTrue(matrix.FLIP_BLOCKERS)

    def test_fixtures_negativas_todas_falham(self):
        fixtures = sorted((LANE / "fixtures").glob("*.json"))
        self.assertGreaterEqual(len(fixtures), 12)
        for f in fixtures:
            with self.subTest(fixture=f.name):
                erros, _ = checker.check(json.loads(f.read_text()))
                self.assertTrue(erros, f.name)

    def test_unidade_temp_mc_vs_celsius(self):
        c = matrix.classificar_unidade
        self.assertEqual(c("temp", 45000), "coerente-desenho")
        self.assertEqual(c("temp", 45), "incoerente")
        self.assertEqual(c("temp", 0), "coerente-desenho")
        self.assertEqual(c("temp", -5000), "coerente-desenho")
        self.assertEqual(c("temp", 125001), "incoerente")

    def test_unidade_pwm_faixa_fechada(self):
        c = matrix.classificar_unidade
        self.assertEqual(c("pwm", 0), "coerente-desenho")
        self.assertEqual(c("pwm", 255), "coerente-desenho")
        self.assertEqual(c("pwm", 256), "incoerente")
        self.assertEqual(c("pwm", -1), "incoerente")

    def test_unidade_por_tipo(self):
        c = matrix.classificar_unidade
        self.assertEqual(c("in", 3300), "coerente-desenho")
        self.assertEqual(c("in", 3), "incoerente")
        self.assertEqual(c("power", 5000000), "coerente-desenho")
        self.assertEqual(c("power", 5), "incoerente")
        self.assertEqual(c("fan", 3000), "coerente-desenho")
        self.assertEqual(c("fan", -100), "incoerente")
        self.assertEqual(c("curr", 2), "coerente-desenho")
        self.assertEqual(c("curr", 999999), "incoerente")
        self.assertEqual(c("desconhecido", 1), "incoerente")

    def test_tipos_estritos_bool_float_string(self):
        c = matrix.classificar_unidade
        for lixo in (True, 45000.0, "45000", None):
            self.assertEqual(c("temp", lixo), "incoerente")
        m = atual()
        m["hw_prova"] = False
        self.assertIn("TIPO_INVALIDO", codigos(checker.check(m)[0]))
        m = atual()
        m["flashable"] = "false"
        self.assertIn("TIPO_INVALIDO", codigos(checker.check(m)[0]))

    def test_nome_nao_e_registro_nem_unico(self):
        for campo, codigo in (("nome_e_registro", "NOME_COMO_REGISTRO"),
                              ("nome_e_unico", "NOME_COMO_UNICO"),
                              ("bind_por_indice", "BIND_POR_INDICE_HWMON"),
                              ("bind_por_label", "BIND_POR_LABEL"),
                              ("label_e_identidade", "LABEL_COMO_IDENTIDADE"),
                              ("indice_e_identidade", "INDICE_COMO_IDENTIDADE")):
            m = atual()
            m["hwmon"][campo] = True
            self.assertIn(codigo, codigos(checker.check(m)[0]), campo)
        m = atual()
        m["hwmon"]["nome_proposto"] = "rodin-lvts"
        self.assertIn("NOME_HWMON_INVALIDO", codigos(checker.check(m)[0]))

    def test_canais_1_based_sem_inventado(self):
        m = atual()
        m["canais"][0]["canal"] = "temp0"
        self.assertIn("CANAL_HWMON_INVENTADO", codigos(checker.check(m)[0]))
        m = atual()
        m["canais"].append(dict(m["canais"][0], canal="pwm1", tipo="pwm"))
        self.assertIn("CANAL_HWMON_INVENTADO", codigos(checker.check(m)[0]))
        m = atual()
        m["canais"] = m["canais"][:1]
        self.assertIn("CANAL_AUSENTE", codigos(checker.check(m)[0]))

    def test_sem_registro_tudo_null_inclusive_zero(self):
        for campo, codigo in matrix.CANAL_NULL_CODIGOS.items():
            for valor in (0, 45000):
                m = atual()
                m["canais"][0][campo] = valor
                self.assertIn(codigo, codigos(checker.check(m)[0]),
                              f"{campo}={valor}")

    def test_escrita_hwmon_fechada(self):
        for campo in matrix.ESCRITA_KEYS - {"escrita_autorizada"}:
            m = atual()
            m["escrita"][campo] = 0
            self.assertIn("ESCRITA_HWMON_SEM_AUTORIZACAO",
                          codigos(checker.check(m)[0]), campo)
        m = atual()
        m["escrita"]["escrita_autorizada"] = True
        self.assertIn("ESCRITA_HWMON_SEM_AUTORIZACAO",
                      codigos(checker.check(m)[0]))

    def test_cooler_e_cooling_maps_travados(self):
        m = atual()
        m["cooler"]["fan_canais"] = 1
        self.assertIn("COOLER_INVENTADO", codigos(checker.check(m)[0]))
        m = atual()
        m["cooler"]["cooling_device"] = "cooling_device0"
        self.assertIn("COOLER_INVENTADO", codigos(checker.check(m)[0]))
        m = atual()
        m["cooling_maps"] = [{"map": "desenho"}]
        m["cooling_maps_count"] = 1
        self.assertIn("COOLING_MAP_NAO_AUTORIZADO",
                      codigos(checker.check(m)[0]))

    def test_envelope_nunca_autoriza(self):
        for campo in ("authorizes", "authorizes_flip"):
            m = atual()
            m[campo] = True
            self.assertIn("AUTORIZACAO_INVALIDA",
                          codigos(checker.check(m)[0]), campo)
        m = atual()
        m["decisao"]["flip"] = True
        self.assertIn("AUTORIZACAO_INVALIDA", codigos(checker.check(m)[0]))
        m = atual()
        m["hw_prova"] = 1
        self.assertIn("HW_PROVA_NAO_ZERO", codigos(checker.check(m)[0]))

    def test_casos_unidade_cobertura_e_veredito(self):
        m = atual()
        m["casos_unidade"] = [c for c in m["casos_unidade"]
                              if c["id"] != "pwm-acima"]
        self.assertIn("CASO_AUSENTE", codigos(checker.check(m)[0]))
        m = atual()
        caso = next(c for c in m["casos_unidade"] if c["id"] == "pwm-acima")
        caso["veredito"] = "coerente-desenho"
        self.assertIn("VEREDITO_DIVERGENTE", codigos(checker.check(m)[0]))

    def test_lixo_multi_erro_sem_explodir(self):
        erros, _ = checker.check({"command": "x", "hwmon": [1, {"a": None}]})
        self.assertGreater(len(erros), 3)
        self.assertIn("CHAVE_PROIBIDA", codigos(erros))
        self.assertEqual(checker.check(None)[0], ["TIPO_INVALIDO:$"])
        self.assertTrue(checker.check([1, 2])[0])

    def test_cli_exit_0_1_2(self):
        exe = [sys.executable, "-B", str(LANE / "hwmon10_checker.py")]
        ok = subprocess.run(exe + [str(LANE / "atual-hwmon-desenho.json")],
                            capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0, ok.stdout)
        saida = json.loads(ok.stdout)
        self.assertIs(saida["authorizes"], False)
        self.assertTrue(saida["flip_blockers"])
        neg = subprocess.run(
            exe + [str(LANE / "fixtures/20-cooler-fan.json")],
            capture_output=True, text=True)
        self.assertEqual(neg.returncode, 1)
        with tempfile.TemporaryDirectory() as td:
            for nome, conteudo in (("dup.json", '{"a":1,"a":2}'),
                                   ("nan.json", '{"a":NaN}'),
                                   ("lixo.json", "nao-json")):
                p = pathlib.Path(td) / nome
                p.write_text(conteudo)
                r = subprocess.run(exe + [str(p)],
                                   capture_output=True, text=True)
                self.assertEqual(r.returncode, 2, nome)
                self.assertIs(json.loads(r.stdout)["authorizes"], False)

    def test_doc_e_modulos_da_lane(self):
        doc = DOC.read_text()
        for trecho in ("NAO-FLASHABLE", "HW=0", "authorizes=false",
                       "cooling-maps=0", "nenhum cooler inventado",
                       "w10-73-hwmon10"):
            self.assertIn(trecho, doc)
        modulos = sorted(p.name for p in LANE.glob("*.py"))
        self.assertEqual(modulos,
                         ["hwmon10_checker.py", "hwmon10_matrix.py"])
        fonte = "".join((LANE / n).read_text() for n in modulos)
        for proibido in ("subprocess", "os.system", "socket",
                         "urllib", "requests"):
            self.assertNotIn(proibido, fonte)

    def test_mutacao_profunda_nao_vaza(self):
        m = atual()
        copia = copy.deepcopy(m)
        copia["hwmon"]["registrados"] = ["hwmon0"]
        copia["hwmon"]["registrados_count"] = 1
        self.assertIn("HWMON_REGISTRADO_SEM_PROVA",
                      codigos(checker.check(copia)[0]))
        self.assertEqual(checker.check(m)[0], [])


if __name__ == "__main__":
    unittest.main()
