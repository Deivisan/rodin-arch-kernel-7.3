"""Testes da lane w8-73-overlay8 (offline, NAO-FLASHABLE, HW0)."""
import copy
import importlib.util
import json
import subprocess
import sys
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
LANE = RAIZ / "lab/swarm/w8-73-overlay8"
spec = importlib.util.spec_from_file_location(
    "overlay8_checker", LANE / "overlay8_checker.py")
check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check)
grafo = check.overlay8_grafo

MOTIVOS = {
    "fail_authorizes": "authorizes",
    "fail_authorizes_zero": "authorizes",
    "fail_flashable": "NAO-FLASHABLE",
    "fail_gate_pass_inventado": "NAO-RODADO",
    "fail_hw_executado": "hw_executado",
    "fail_null_com_dado": "null honesto",
    "fail_composta_parcial": "parcial",
    "fail_pilha_de_um": "pilha de 1",
    "fail_ordem_faltando": "permutacao exata",
    "fail_ordem_duplicada": "permutacao exata",
    "fail_ordem_dependencia_depois": "so entra depois",
    "fail_simbolo_nao_resolvido": "nao resolvido",
    "fail_simbolo_dois_fornecedores": "dois overlays",
    "fail_simbolo_sombreia_base": "sombreamento",
    "fail_auto_dependencia": "auto-dependencia",
    "fail_ciclo_dependencia": "ciclo de dependencia",
    "fail_sobrescrita_silenciosa": "sobrescrita silenciosa",
    "fail_sobrescreve_fantasma": "fantasma",
    "fail_sobrescreve_posterior": "entra depois",
    "fail_compatible_disjunto_base": "compatible disjunto",
    "fail_sha_duplicado": "sha256 duplicado",
    "fail_arquivo_duplicado": "arquivo_dtbo duplicado",
    "fail_id_duplicado": "id duplicado",
    "fail_chave_extra_topo": "chaves",
    "fail_float_hw": "float proibido",
    "fail_binding_como_fonte": "binding",
    "fail_caminho_relativo": "caminho absoluto",
}


def ler(nome):
    return check.carregar((LANE / nome).read_text(encoding="utf-8"))


class Overlay8Test(unittest.TestCase):
    def test_matriz_canonica_null_honesto(self):
        doc = ler("matriz.json")
        check.validar(doc)
        self.assertEqual(doc["pilha"]["estado"], "NAO_EXTRAIDO")
        self.assertIs(doc["authorizes"], False)
        self.assertIs(doc["flashable"], False)
        self.assertEqual(doc["hw_executado"], 0)

    def test_fixtures_pass(self):
        passes = sorted((LANE / "fixtures").glob("pass_*.json"))
        self.assertGreaterEqual(len(passes), 3)
        for f in passes:
            check.validar(check.carregar(f.read_text(encoding="utf-8")))

    def test_fixtures_fail_com_motivo(self):
        fails = sorted((LANE / "fixtures").glob("fail_*.json"))
        self.assertGreaterEqual(len(fails), 12)
        for f in fails:
            with self.assertRaises(check.Falha, msg=f.name) as ctx:
                check.validar(
                    check.carregar(f.read_text(encoding="utf-8")))
            self.assertIn(MOTIVOS[f.stem], str(ctx.exception), f.name)

    def test_sem_fixture_orfa(self):
        fails = {f.stem for f in (LANE / "fixtures").glob("fail_*.json")}
        self.assertEqual(fails, set(MOTIVOS))

    def test_fixtures_uma_linha(self):
        for f in (LANE / "fixtures").glob("*.json"):
            texto = f.read_text(encoding="utf-8")
            self.assertEqual(texto.count("\n"), 1, f.name)
            json.loads(texto)

    def test_cli_exit_codes(self):
        ok = subprocess.run(
            [sys.executable, str(LANE / "overlay8_checker.py"),
             str(LANE / "matriz.json")], capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
        mau = subprocess.run(
            [sys.executable, str(LANE / "overlay8_checker.py"),
             str(LANE / "fixtures/fail_ciclo_dependencia.json")],
            capture_output=True, text=True)
        self.assertEqual(mau.returncode, 1)
        sem = subprocess.run(
            [sys.executable, str(LANE / "overlay8_checker.py")],
            capture_output=True, text=True)
        self.assertEqual(sem.returncode, 2)

    def test_json_estrito(self):
        for texto in ('{"a": 1, "a": 2}', '{"a": NaN}',
                      '{"a": Infinity}', "nao-json", "[1, 2]"):
            with self.assertRaises(check.Falha):
                check.carregar(texto)

    def test_mutacoes_travas(self):
        base = ler("fixtures/pass_dois_overlays_dependencia_sintetico.json")
        mutacoes = [
            lambda d: d.update(verdict="OK"),
            lambda d: d.update(kernel="6.6"),
            lambda d: d.update(lane="w1-73-overlay"),
            lambda d: d["gates"].update(hw="PASS"),
            lambda d: d.update(hw_executado=False),
            lambda d: d.pop("pilha"),
        ]
        for i, mut in enumerate(mutacoes):
            doc = copy.deepcopy(base)
            mut(doc)
            with self.assertRaises(check.Falha, msg=f"mutacao {i}"):
                check.validar(doc)

    def test_mutacoes_composicao(self):
        base = ler(
            "fixtures/pass_tres_cadeia_sobrescrita_declarada_sintetico.json")
        mutacoes = [
            # ordem invertida quebra dependencia de gama/beta
            lambda d: d["pilha"].update(
                ordem_aplicacao=["gama", "beta", "alfa"]),
            # simbolo requerido some da base e de alfa
            lambda d: d["pilha"]["overlays"][0].update(
                fornece_simbolos=[]),
            # sobrescrita declarada para propriedade errada = fantasma
            # + silenciosa
            lambda d: d["pilha"]["overlays"][2]["sobrescreve"][0].update(
                propriedade="reg"),
            # alvo duplicado dentro do mesmo overlay
            lambda d: d["pilha"]["overlays"][0]["alvos"].append(
                {"caminho": "/soc/alfa@0", "propriedades": ["status"]}),
            # proveniencia hw73 com HW=0
            lambda d: d.update(proveniencia={
                "fonte": "hw73", "metodo": "medicao_hw66",
                "sha256": "f" * 64}),
        ]
        for i, mut in enumerate(mutacoes):
            doc = copy.deepcopy(base)
            mut(doc)
            with self.assertRaises(check.Falha, msg=f"mutacao {i}"):
                check.validar(doc)

    def test_grafo_ciclo_direto_e_indireto(self):
        with self.assertRaises(grafo.FalhaGrafo):
            grafo.detectar_ciclo({"a": {"a"}})
        with self.assertRaises(grafo.FalhaGrafo):
            grafo.detectar_ciclo({"a": {"b"}, "b": {"c"}, "c": {"a"}})

    def test_grafo_ordem_topologica(self):
        ordem = grafo.detectar_ciclo(
            {"gama": {"alfa"}, "beta": {"alfa"}, "alfa": set()})
        self.assertLess(ordem.index("alfa"), ordem.index("beta"))
        self.assertLess(ordem.index("alfa"), ordem.index("gama"))

    def test_grafo_conflitos_respeita_ordem(self):
        doc = ler(
            "fixtures/pass_tres_cadeia_sobrescrita_declarada_sintetico.json")
        conflitos = grafo.conflitos_de_alvo(
            doc["pilha"]["overlays"], doc["pilha"]["ordem_aplicacao"])
        self.assertEqual(
            conflitos, [("alfa", "gama", "/soc/alfa@0", "status")])

    def test_mesmo_caminho_props_distintas_sem_conflito(self):
        doc = ler(
            "fixtures/pass_mesmo_caminho_props_distintas_sintetico.json")
        self.assertEqual(
            grafo.conflitos_de_alvo(doc["pilha"]["overlays"],
                                    doc["pilha"]["ordem_aplicacao"]),
            [])

    def test_modulos_prefixados_overlay8(self):
        modulos = sorted(p.name for p in LANE.glob("*.py"))
        self.assertTrue(modulos)
        for nome in modulos:
            self.assertTrue(nome.startswith("overlay8_"), nome)


if __name__ == "__main__":
    unittest.main()
