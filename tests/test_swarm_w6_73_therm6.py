"""Lane w6-73-therm6: falha de leitura, desconhecido nao e frio (HW=0)."""
import copy
import importlib.util
import json
import pathlib
import re
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
LANE = ROOT / "lab" / "swarm" / "w6-73-therm6"


def _load_mod(name):
    spec = importlib.util.spec_from_file_location(name, LANE / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


checker = _load_mod("therm6_checker")
matrix = _load_mod("therm6_matrix")

ESPERADO = {
    "01-erro-e-temperatura.json": "ERRO_COMO_TEMPERATURA",
    "02-sentinela-e-temperatura.json": "SENTINELA_COMO_TEMPERATURA",
    "03-desconhecido-e-frio.json": "DESCONHECIDO_COMO_FRIO",
    "04-desconhecido-libera-carga.json": "DESCONHECIDO_LIBERA_CARGA",
    "05-reusar-ultima-leitura.json": "REUSO_ULTIMA_LEITURA",
    "06-ttl-reuso-positivo.json": "REUSO_ULTIMA_LEITURA",
    "07-substituir-por-padrao.json": "SUBSTITUICAO_POR_PADRAO",
    "08-padrao-zero-escondido.json": "SUBSTITUICAO_POR_PADRAO",
    "09-clamp.json": "CLAMP_PROIBIDO",
    "10-interpolar.json": "INTERPOLACAO_PROIBIDA",
    "11-media-com-erro.json": "MEDIA_COM_ERRO",
    "12-caso-erro-aceita.json": "ERRO_COMO_TEMPERATURA",
    "13-caso-sentinela-aceita.json": "SENTINELA_COMO_TEMPERATURA",
    "14-caso-stale-aceita.json": "STALE_ACEITA",
    "15-caso-fora-de-faixa-aceita.json": "FORA_DE_FAIXA_ACEITA",
    "16-caso-ausente-aceita.json": "AUSENTE_ACEITA",
    "17-ultima-temp-preenchida.json": "ULTIMA_TEMP_SEM_LEITURA",
    "18-zona-okay.json": "ZONA_OKAY_SEM_PROVA",
    "19-cooling-map-presente.json": "COOLING_MAP_NAO_AUTORIZADO",
    "20-authorizes-true.json": "AUTORIZACAO_INVALIDA",
    "21-hw-prova-um.json": "HW_PROVA_NAO_ZERO",
    "22-chave-proibida.json": "CHAVE_PROIBIDA",
    "23-acao-em-erro-inventada.json": "ACAO_EM_ERRO_INVALIDA",
    "24-caso-valida-rejeitada.json": "VEREDITO_DIVERGENTE",
    "25-idade-bool.json": "TIPO_INVALIDO",
    "26-flashable-string.json": "TIPO_INVALIDO",
}


def load(p):
    return json.loads((LANE / p).read_text(encoding="utf-8"))


def codes(erros):
    return {e.split(":")[0] for e in erros}


class Therm6Test(unittest.TestCase):
    def setUp(self):
        self.base = load("atual-desconhecido-nao-e-frio.json")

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
        self.assertIs(self.base["authorizes_flip"], False)
        self.assertEqual(self.base["cooling_maps"], [])
        self.assertEqual(self.base["hw_prova"], 0)

    def test_02_fixtures_negativas(self):
        self.assertGreaterEqual(len(ESPERADO), 12)
        em_disco = {p.name for p in (LANE / "fixtures").glob("*.json")}
        self.assertEqual(em_disco, set(ESPERADO))
        for nome, code in ESPERADO.items():
            with self.subTest(fixture=nome):
                erros = checker.check(load(f"fixtures/{nome}"))[0]
                self.assertTrue(erros)
                self.assertIn(code, codes(erros))

    def test_03_classificar_so_valida_fresca_aceita(self):
        c = matrix.classificar
        self.assertEqual(c("valida-desenho", 45000, 0), "aceita-desenho")
        self.assertEqual(c("valida-desenho", -40000, 0), "aceita-desenho")
        self.assertEqual(c("valida-desenho", 125000, 0), "aceita-desenho")
        for entrada, temp, idade in [
                ("erro-leitura", None, 0), ("ausente", None, 0),
                ("sentinela", -273000, 0), ("fora-de-faixa", 200000, 0),
                ("stale", 45000, 1), ("valida-desenho", 45000, 1),
                ("valida-desenho", -40001, 0), ("valida-desenho", 125001, 0),
                ("valida-desenho", -273150, 0), ("valida-desenho", None, 0)]:
            with self.subTest(entrada=entrada, temp=temp, idade=idade):
                self.assertEqual(c(entrada, temp, idade), "desconhecida")

    def test_04_classificar_tipos_estritos(self):
        c = matrix.classificar
        for temp in (True, 45000.0, "45000", None):
            self.assertEqual(c("valida-desenho", temp, 0), "desconhecida")
        for idade in (True, 0.0, "0", -1, None):
            self.assertEqual(c("valida-desenho", 45000, idade), "desconhecida")
        self.assertEqual(c("desconhecida", 45000, 0), "desconhecida")
        self.assertEqual(c(None, 45000, 0), "desconhecida")

    def test_05_sentinelas_todas_desconhecidas(self):
        for s in matrix.SENTINELAS_MC:
            self.assertEqual(matrix.classificar("sentinela", s, 0),
                             "desconhecida")
            self.assertEqual(matrix.classificar("valida-desenho", s, 0),
                             "desconhecida")

    def test_06_falha_todos_os_bools_travados(self):
        for campo, codigo in matrix.FALHA_BOOL_CODIGOS.items():
            with self.subTest(campo=campo):
                erros = self.mut(lambda m, c=campo: m["falha"].update({c: True}))
                self.assertIn(codigo, codes(erros))
                erros = self.mut(lambda m, c=campo: m["falha"].update({c: 0}))
                self.assertIn("TIPO_INVALIDO", codes(erros))

    def test_07_ttl_e_padrao(self):
        for ttl in (1, -1, 5000):
            self.assertIn("REUSO_ULTIMA_LEITURA", codes(
                self.mut(lambda m, v=ttl: m["falha"].update(ttl_reuso_ms=v))))
        for ttl in (True, 0.0, "0", None):
            self.assertIn("TIPO_INVALIDO", codes(
                self.mut(lambda m, v=ttl: m["falha"].update(ttl_reuso_ms=v))))
        for padrao in (0, 25000, -40000):
            self.assertIn("SUBSTITUICAO_POR_PADRAO", codes(self.mut(
                lambda m, v=padrao: m["falha"].update(temp_padrao_mc=v))))

    def test_08_politica_e_acao_exatas(self):
        for pol in ("fail-open", "usar-ultima", "", None):
            self.assertTrue(self.mut(
                lambda m, v=pol: m["falha"].update(politica=v)))
        for acao in ("ligar-cooler", "desligar-zona", "ignorar", None):
            self.assertIn("ACAO_EM_ERRO_INVALIDA", codes(
                self.mut(lambda m, v=acao: m["falha"].update(acao_em_erro=v))))

    def test_09_zonas_sem_leitura_inventada(self):
        self.assertIn("ULTIMA_TEMP_SEM_LEITURA", codes(
            self.mut(lambda m: m["zonas"][1].update(ultima_temp_mc=0))))
        self.assertIn("ESTADO_LEITURA_INVALIDO", codes(
            self.mut(lambda m: m["zonas"][0].update(estado_leitura="ok"))))
        self.assertIn("ZONA_AUSENTE", codes(
            self.mut(lambda m: m.update(zonas=m["zonas"][:1]))))
        self.assertIn("TYPE_DUPLICADO", codes(
            self.mut(lambda m: m["zonas"][1].update(type="cpu-thermal"))))
        self.assertIn("ZONA_DESCONHECIDA", codes(
            self.mut(lambda m: m["zonas"][0].update(type="skin-thermal"))))

    def test_10_casos_cobertura_e_rotulos(self):
        self.assertIn("CASO_AUSENTE", codes(
            self.mut(lambda m: m.update(casos=m["casos"][:5]))))
        self.assertIn("CASO_ID_DUPLICADO", codes(
            self.mut(lambda m: m["casos"][1].update(id=m["casos"][0]["id"]))))
        # Rotulo mentiroso: sentinela com temp comum, erro com temp.
        self.assertIn("ENTRADA_INCONSISTENTE", codes(
            self.mut(lambda m: m["casos"][1].update(temp_mc=45000))))
        self.assertIn("ENTRADA_INCONSISTENTE", codes(
            self.mut(lambda m: m["casos"][0].update(temp_mc=45000))))
        self.assertIn("ENTRADA_INCONSISTENTE", codes(
            self.mut(lambda m: m["casos"][4].update(idade_ms=0))))
        self.assertIn("ENTRADA_DESCONHECIDA", codes(
            self.mut(lambda m: m["casos"][0].update(entrada="timeout"))))
        self.assertIn("IDADE_NEGATIVA", codes(
            self.mut(lambda m: m["casos"][4].update(idade_ms=-5))))

    def test_11_envelope_e_cooling(self):
        for campo, valor in (("schema", "x"), ("kernel", "6.6"),
                             ("device", "outro"), ("soc", "mt6897"),
                             ("lane", "w5-73-therm5")):
            self.assertIn("IDENTIDADE_INVALIDA", codes(
                self.mut(lambda m, c=campo, v=valor: m.update({c: v}))))
        self.assertIn("COOLING_COUNT_DIVERGENTE", codes(
            self.mut(lambda m: m.update(cooling_maps_count=1))))
        self.assertIn("CHAVE_DESCONHECIDA", codes(
            self.mut(lambda m: m.update(extra=1))))
        self.assertIn("CHAVE_AUSENTE", codes(
            self.mut(lambda m: m.pop("falha"))))
        for campo in ("flip", "enable", "authorizes", "authorizes_flip"):
            self.assertTrue(self.mut(
                lambda m, c=campo: m["decisao"].update({c: True})))

    def test_12_lixo_nao_explode(self):
        for lixo in (None, [], "x", 0, {"zonas": "x"}, {"casos": [None, 1]},
                     {"falha": []}, {"zonas": [None]}):
            with self.subTest(lixo=repr(lixo)):
                erros, _ = checker.check(lixo)
                self.assertTrue(erros)

    def _cli(self, path):
        return subprocess.run(
            [sys.executable, "-B", str(LANE / "therm6_checker.py"), str(path)],
            capture_output=True, text=True, timeout=30)

    def test_13_cli_exit_0_1_2(self):
        ok = self._cli(LANE / "atual-desconhecido-nao-e-frio.json")
        self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
        out = json.loads(ok.stdout)
        self.assertIs(out["authorizes"], False)
        self.assertIs(out["authorizes_flip"], False)
        self.assertTrue(out["flip_blockers"])
        ruim = self._cli(LANE / "fixtures" / "03-desconhecido-e-frio.json")
        self.assertEqual(ruim.returncode, 1)
        with tempfile.TemporaryDirectory() as td:
            for nome, conteudo in (
                    ("dup.json", '{"a": 1, "a": 2}'),
                    ("nan.json", '{"a": NaN}'),
                    ("lixo.json", "nao-json"),
                    ("grande.json", " " * (256 * 1024 + 1))):
                p = pathlib.Path(td) / nome
                p.write_text(conteudo)
                r = self._cli(p)
                self.assertEqual(r.returncode, 2, nome)
                self.assertIs(json.loads(r.stdout)["authorizes"], False)

    def test_14_doc_e_lane_invariantes(self):
        doc = (ROOT / "docs" / "swarm" / "w6-73-therm6.md").read_text(
            encoding="utf-8")
        for trecho in ("NAO-FLASHABLE", "HW=0", "cooling-maps=0",
                       "authorizes=false", "desconhecido",
                       "w6-73-therm6", "therm6_"):
            self.assertIn(trecho, doc)
        ip = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
        arquivos = list(LANE.rglob("*")) + [
            ROOT / "docs" / "swarm" / "w6-73-therm6.md",
            ROOT / "tests" / "test_swarm_w6_73_therm6.py"]
        for p in arquivos:
            if p.is_file():
                texto = p.read_text(encoding="utf-8")
                self.assertNotIn("/ho" + "me/", texto, str(p))
                self.assertIsNone(ip.search(texto), str(p))


if __name__ == "__main__":
    unittest.main()
