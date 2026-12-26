import copy
import importlib.util
import json
import pathlib
import subprocess
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
LANE = ROOT / "lab" / "swarm" / "w11-73-mfd11"
_spec = importlib.util.spec_from_file_location(
    "mfd11_checker", LANE / "mfd11_checker.py")
mfd11 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mfd11)

ESPERADO_FAIL = {
    "fail-authorizes-true": "authorizes deve ser false",
    "fail-authorizes-string": "authorizes deve ser false",
    "fail-flashable-true": "flashable deve ser false",
    "fail-hw-bool": "hw_executado deve ser int 0",
    "fail-gate-pass": "deve ser NAO-RODADO",
    "fail-null-com-pai": "FILHOS_NULL exige desenho.pai null",
    "fail-filhos-vazio": "lista de 1..16",
    "fail-driver-nao-null": "driver deve ser null",
    "fail-compatible-nao-null": "compatible deve ser null",
    "fail-id-duplicado": "ids dos filhos",
    "fail-id-buraco": "ids dos filhos",
    "fail-filhos-desordenados": "ordem canonica",
    "fail-janela-sobreposta": "janelas sobrepostas",
    "fail-janela-fora-pai": "fora da janela do pai",
    "fail-janela-desalinhada": "desalinhada",
    "fail-irq-duplicada": "irq.indice duplicado",
    "fail-irq-fora-total": ">= irq_total",
    "fail-ciclo-dependencia": "ciclo de dependencias",
    "fail-dependencia-desconhecida": "dependencia desconhecida",
    "fail-probe-viola-dependencia": "ordem_probe viola dependencia",
    "fail-remocao-nao-inversa": "ordem_remocao deve ser o inverso",
    "fail-resumo-errado": "resumo.bytes_janelas deve ser 352",
    "fail-fonte-hw73": "sintetico_forma",
    "fail-sha-invalido": "sha256 deve ser 64 hex",
    "fail-claim-bind": "claim bind_pai_73 deve ser false",
    "fail-chave-extra": "chave extra",
    "fail-float": "float proibido",
    "fail-papel-invalido": "papel invalido",
    "fail-janela-pai-nao-pot2": "potencia de 2",
    "fail-soc-errado": "soc divergente",
}


def load(name):
    return mfd11.load_strict((LANE / name).read_text(encoding="utf-8"))


class TestMfd11(unittest.TestCase):
    def test_01_matriz_canonica_filhos_null(self):
        doc = load("matriz.json")
        self.assertEqual(mfd11.validate(doc), [])
        self.assertEqual(doc["estado"], "FILHOS_NULL")
        self.assertIsNone(doc["desenho"]["filhos"])
        self.assertIsNone(doc["desenho"]["pai"])
        self.assertIsNone(doc["proveniencia"])

    def test_02_travas_topo_matriz(self):
        doc = load("matriz.json")
        self.assertEqual(doc["verdict"], "BLOCKED")
        self.assertIs(doc["authorizes"], False)
        self.assertIs(doc["flashable"], False)
        self.assertEqual(doc["hw_executado"], 0)
        self.assertTrue(all(v == "NAO-RODADO" for v in doc["gates"].values()))
        self.assertTrue(all(v is False for v in doc["claims"].values()))

    def test_03_pass_fixtures(self):
        for p in sorted((LANE / "fixtures").glob("pass-*.json")):
            with self.subTest(p.name):
                self.assertEqual(mfd11.validate(load(f"fixtures/{p.name}")), [])

    def test_04_fail_fixtures_motivo(self):
        self.assertGreaterEqual(len(ESPERADO_FAIL), 12)
        for nome, trecho in ESPERADO_FAIL.items():
            with self.subTest(nome):
                erros = mfd11.validate(load(f"fixtures/{nome}.json"))
                self.assertTrue(erros, nome)
                self.assertTrue(any(trecho in e for e in erros),
                                f"{nome}: {erros}")

    def test_05_sem_fixture_orfa(self):
        arquivos = {p.stem for p in (LANE / "fixtures").glob("*.json")}
        esperados = set(ESPERADO_FAIL) | {
            "pass-filhos-null", "pass-desenho-sintetico",
            "pass-cell-unica-sem-irq-janela"}
        self.assertEqual(arquivos, esperados)

    def test_06_desenho_sintetico_derivado(self):
        doc = load("fixtures/pass-desenho-sintetico.json")
        filhos = doc["desenho"]["filhos"]
        self.assertEqual([f["id"] for f in filhos], [0, 1, 2])
        self.assertTrue(all(f["driver"] is None for f in filhos))
        self.assertTrue(all(f["compatible"] is None for f in filhos))
        self.assertEqual(doc["desenho"]["resumo"]["bytes_janelas"],
                         64 + 256 + 32)
        self.assertEqual(doc["desenho"]["ordem_remocao"],
                         list(reversed(doc["desenho"]["ordem_probe"])))

    def test_07_janelas_encostadas_ok_sobreposta_fail(self):
        doc = load("fixtures/pass-desenho-sintetico.json")
        # adc 256..320 encosta em keys 320..352: valido (pass). 1 stride
        # para tras sobrepoe.
        doc["desenho"]["filhos"][2]["janela"] = {"offset": 316, "size": 32}
        erros = mfd11.validate(doc)
        self.assertTrue(any("sobrepostas" in e for e in erros), erros)

    def test_08_mutacao_vazio_e_tipos(self):
        self.assertTrue(mfd11.validate({}))
        self.assertTrue(mfd11.validate([]))
        self.assertTrue(mfd11.validate(None))
        doc = load("matriz.json")
        doc["authorizes"] = 0
        self.assertTrue(any("authorizes" in e for e in mfd11.validate(doc)))
        doc = load("matriz.json")
        doc["hw_executado"] = -1
        self.assertTrue(any("hw_executado" in e
                            for e in mfd11.validate(doc)))

    def test_09_mutacao_filho_bool_id(self):
        doc = load("fixtures/pass-desenho-sintetico.json")
        doc["desenho"]["filhos"][0]["id"] = True
        self.assertTrue(any(".id deve ser int" in e
                            for e in mfd11.validate(doc)))

    def test_10_mutacao_estado_parcial(self):
        doc = load("fixtures/pass-desenho-sintetico.json")
        doc["desenho"]["filhos"] = None
        self.assertTrue(mfd11.validate(doc))
        doc = load("matriz.json")
        doc["estado"] = "DESENHO_SINTETICO"
        self.assertTrue(mfd11.validate(doc))
        doc = load("matriz.json")
        doc["estado"] = "EXTRAIDO"
        self.assertTrue(any("estado deve ser" in e
                            for e in mfd11.validate(doc)))

    def test_11_mutacao_dependencia_self_e_desordenada(self):
        doc = load("fixtures/pass-desenho-sintetico.json")
        doc["desenho"]["filhos"][0]["depende_de"] = ["cell_adc"]
        self.assertTrue(any("proprio filho" in e
                            for e in mfd11.validate(doc)))
        doc = load("fixtures/pass-desenho-sintetico.json")
        doc["desenho"]["filhos"][0]["depende_de"] = [
            "cell_keys", "cell_core"]
        self.assertTrue(any("unico e ordenado" in e
                            for e in mfd11.validate(doc)))

    def test_12_json_estrito(self):
        with self.assertRaises(ValueError):
            mfd11.load_strict('{"a":1,"a":2}')
        with self.assertRaises(ValueError):
            mfd11.load_strict('{"a":NaN}')
        with self.assertRaises(ValueError):
            mfd11.load_strict('{"a":Infinity}')

    def test_13_cli_exit_codes(self):
        def run(*args):
            return subprocess.run(
                [sys.executable, str(LANE / "mfd11_checker.py"), *args],
                capture_output=True, text=True)
        self.assertEqual(run(str(LANE / "matriz.json")).returncode, 0)
        self.assertEqual(
            run(str(LANE / "fixtures" / "fail-driver-nao-null.json"))
            .returncode, 1)
        self.assertEqual(run().returncode, 2)
        self.assertEqual(run(str(LANE / "nao-existe.json")).returncode, 2)

    def test_14_fonte_real_nunca_apresenta_cells(self):
        for fonte, metodo in (("vendor", "extracao_overlay"),
                              ("binding", "schema"),
                              ("datasheet", "leitura"),
                              ("hw66", "medicao_hw66")):
            doc = load("fixtures/pass-desenho-sintetico.json")
            doc["proveniencia"].update(fonte=fonte, metodo=metodo)
            with self.subTest(fonte):
                self.assertTrue(any("sintetico_forma" in e
                                    for e in mfd11.validate(doc)))

    def test_15_copia_profunda_sem_alias(self):
        doc = load("fixtures/pass-desenho-sintetico.json")
        mut = copy.deepcopy(doc)
        mut["claims"]["transfers_hw66_73"] = True
        self.assertEqual(mfd11.validate(doc), [])
        self.assertTrue(mfd11.validate(mut))

    def test_16_fixtures_uma_linha(self):
        for p in sorted((LANE / "fixtures").glob("*.json")):
            texto = p.read_text(encoding="utf-8")
            self.assertEqual(texto.count("\n"), 1, p.name)
            json.loads(texto)


if __name__ == "__main__":
    unittest.main()
