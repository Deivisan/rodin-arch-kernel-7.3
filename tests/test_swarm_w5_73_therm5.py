"""Lane w5-73-therm5: identidade por type, indice efemero (HW=0)."""
import copy
import importlib.util
import json
import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
LANE = ROOT / "lab" / "swarm" / "w5-73-therm5"
spec = importlib.util.spec_from_file_location(
    "therm5_checker", LANE / "therm5_checker.py")
checker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checker)

ESPERADO = {
    "01-bind-por-indice.json": "BIND_POR_INDICE",
    "02-indice-estavel.json": "INDICE_NAO_ESTAVEL",
    "03-type-duplicado.json": "TYPE_DUPLICADO",
    "04-type-alias.json": "TYPE_NAO_CANONICO",
    "05-zona-inventada.json": "ZONA_DESCONHECIDA",
    "06-zona-ausente.json": "ZONA_AUSENTE",
    "07-indice-duplicado.json": "INDICE_SNAPSHOT_DUPLICADO",
    "08-indice-bool.json": "TIPO_INVALIDO",
    "09-indice-negativo.json": "INDICE_FORA_DE_FAIXA",
    "10-cooler-inventado.json": "COOLER_SEM_PROVA",
    "11-cooling-map-presente.json": "COOLING_MAP_NAO_AUTORIZADO",
    "12-cooling-count-divergente.json": "COOLING_COUNT_DIVERGENTE",
    "13-authorizes-true.json": "AUTORIZACAO_INVALIDA",
    "14-flashable-string.json": "TIPO_INVALIDO",
    "15-zona-okay.json": "ZONA_OKAY_SEM_PROVA",
    "16-chave-proibida.json": "CHAVE_PROIBIDA",
    "17-ordem-garantida.json": "ORDEM_NAO_GARANTIDA",
    "18-hw-prova-um.json": "HW_PROVA_NAO_ZERO",
    "19-bind-indice-zona.json": "BIND_POR_INDICE",
    "20-snapshot-prova-hw.json": "SNAPSHOT_NAO_E_PROVA_HW",
}


def load(p):
    return json.loads((LANE / p).read_text(encoding="utf-8"))


def codes(erros):
    return {e.split(":")[0] for e in erros}


class Therm5Test(unittest.TestCase):
    def setUp(self):
        self.base = load("atual-identidade-por-type.json")

    def mut(self, fn):
        m = copy.deepcopy(self.base)
        fn(m)
        return checker.check(m)[0]

    def test_01_atual_pass_nao_autoriza(self):
        erros, avisos = checker.check(self.base)
        self.assertEqual(erros, [])
        self.assertTrue(any("NAO-FLASHABLE" in a for a in avisos))
        self.assertTrue(any("cooling-maps=0" in a for a in avisos))
        self.assertIs(self.base["authorizes"], False)
        self.assertEqual(self.base["cooling_maps"], [])

    def test_02_fixtures_negativas_20(self):
        self.assertGreaterEqual(len(ESPERADO), 12)
        for nome, code in ESPERADO.items():
            with self.subTest(fixture=nome):
                erros = checker.check(load(f"fixtures/{nome}"))[0]
                self.assertTrue(erros)
                self.assertIn(code, codes(erros))

    def test_03_bind_por_indice_todas_formas(self):
        for chave in ("thermal_zone0", "cooling_device1", "indice", "zone0"):
            with self.subTest(chave=chave):
                self.assertTrue(self.mut(
                    lambda m, c=chave: m["identidade"].update(chave=c)))
        self.assertIn("BIND_POR_INDICE", codes(self.mut(
            lambda m: m["zonas"][1].update(type="thermal_zone1"))))

    def test_04_type_canonico_sem_alias(self):
        for t in ("CPU-THERMAL", "cpu_thermal", "cpu thermal", "cpu--thermal-x"):
            with self.subTest(type=t):
                self.assertTrue(self.mut(
                    lambda m, v=t: m["zonas"][0].update(type=v)))

    def test_05_tipos_estritos(self):
        for valor in (True, 0.0, "0", None):
            with self.subTest(valor=valor):
                self.assertIn("TIPO_INVALIDO", codes(self.mut(
                    lambda m, v=valor: m["zonas"][0].update(
                        indice_snapshot=v))))
        self.assertIn("TIPO_INVALIDO", codes(self.mut(
            lambda m: m.update(hw_prova=False))))
        self.assertIn("TIPO_INVALIDO", codes(self.mut(
            lambda m: m.update(authorizes=0))))

    def test_06_cooling_sempre_zero(self):
        self.assertIn("COOLING_MAP_NAO_AUTORIZADO", codes(self.mut(
            lambda m: m.update(cooling_maps=[{}], cooling_maps_count=1))))
        self.assertIn("TIPO_INVALIDO", codes(self.mut(
            lambda m: m.update(cooling_maps_count=True))))

    def test_07_zonas_exatas_disabled(self):
        self.assertIn("ZONA_AUSENTE", codes(self.mut(
            lambda m: m.update(zonas=[]))))
        self.assertIn("ZONA_OKAY_SEM_PROVA", codes(self.mut(
            lambda m: m["zonas"][1].update(status="enabled"))))

    def test_08_envelope_exato(self):
        for campo, valor in (("kernel", "6.6"), ("soc", "mt6893"),
                             ("device", "outro"), ("schema", "x")):
            with self.subTest(campo=campo):
                self.assertIn("IDENTIDADE_INVALIDA", codes(self.mut(
                    lambda m, c=campo, v=valor: m.update({c: v}))))

    def test_09_chaves_desconhecidas_e_proibidas(self):
        self.assertIn("CHAVE_DESCONHECIDA", codes(self.mut(
            lambda m: m.update(extra=1))))
        self.assertIn("CHAVE_PROIBIDA", codes(self.mut(
            lambda m: m["snapshot"].update(sysfs_path="x"))))
        self.assertIn("CHAVE_AUSENTE", codes(self.mut(
            lambda m: m.pop("decisao"))))

    def test_10_conteudo_proibido(self):
        for valor in ("../etc", "a;b", "http://x"):
            with self.subTest(valor=valor):
                self.assertIn("CONTEUDO_PROIBIDO", codes(self.mut(
                    lambda m, v=valor: m["snapshot"].update(origem=v))))

    def test_11_lixo_nao_explode_multi_erro(self):
        for lixo in (None, [], "x", 3, {"zonas": "x"}, {"zonas": [None, 1]}):
            with self.subTest(lixo=repr(lixo)):
                self.assertTrue(checker.check(lixo)[0])
        self.assertGreater(len(checker.check({})[0]), 5)

    def test_12_decisao_tudo_false(self):
        for campo in ("flip", "enable", "authorizes", "authorizes_flip"):
            with self.subTest(campo=campo):
                self.assertIn("AUTORIZACAO_INVALIDA", codes(self.mut(
                    lambda m, c=campo: m["decisao"].update({c: True}))))

    def _cli(self, conteudo):
        with tempfile.NamedTemporaryFile(
                "w", suffix=".json", delete=False) as f:
            f.write(conteudo)
            nome = f.name
        try:
            r = subprocess.run(
                [sys.executable, "-B", str(LANE / "therm5_checker.py"), nome],
                capture_output=True, text=True, timeout=30)
            return r.returncode, json.loads(r.stdout)
        finally:
            pathlib.Path(nome).unlink(missing_ok=True)

    def test_13_cli_exit_0_1_2(self):
        rc, out = self._cli(json.dumps(self.base))
        self.assertEqual(rc, 0)
        self.assertIs(out["authorizes"], False)
        self.assertTrue(out["flip_blockers"])
        ruim = copy.deepcopy(self.base)
        ruim["authorizes"] = True
        rc, out = self._cli(json.dumps(ruim))
        self.assertEqual(rc, 1)
        self.assertIs(out["authorizes"], False)
        for lixo in ("{", '{"a":1,"a":2}', '{"a":NaN}'):
            with self.subTest(lixo=lixo):
                rc, out = self._cli(lixo)
                self.assertEqual(rc, 2)
                self.assertIs(out["authorizes"], False)

    def test_14_doc_e_lane_invariantes(self):
        doc = (ROOT / "docs" / "swarm" / "w5-73-therm5.md").read_text(
            encoding="utf-8")
        for termo in ("NAO-FLASHABLE", "HW=0", "cooling-maps=0",
                      "authorizes=false", "thermal_zoneN"):
            self.assertIn(termo, doc)
        modulos = sorted(p.name for p in LANE.glob("*.py"))
        self.assertEqual(modulos, ["therm5_checker.py", "therm5_matrix.py"])
        self.assertGreaterEqual(
            len(list((LANE / "fixtures").glob("*.json"))), 12)

    def test_15_sem_ip_home_nem_pyc(self):
        import re
        ip = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
        for p in LANE.rglob("*"):
            self.assertNotEqual(p.suffix, ".pyc", str(p))
            if p.is_file():
                texto = p.read_text(encoding="utf-8")
                self.assertNotIn("/" + "home/", texto, str(p))
                self.assertIsNone(ip.search(texto), str(p))


if __name__ == "__main__":
    unittest.main()
