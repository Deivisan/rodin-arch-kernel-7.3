"""Testes opp11: parsing desenho OPP, tensao null sem extrapolar."""
import copy
import importlib.util
import json
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/w11-73-opp11"
sys.path.insert(0, str(LANE))


def _load(nome):
    spec = importlib.util.spec_from_file_location(nome, LANE / f"{nome}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


parser = _load("opp11_parser")
checker = _load("opp11_checker")
Opp11Error = parser.Opp11Error


def tabela(piso=300, teto=2100, **kw):
    status = kw.get("status", "disabled")
    extra_opp = kw.get("extra_opp", "")
    extra_tab = kw.get("extra_tab", "")
    shared = kw.get("shared", "opp-shared;")
    meio = kw.get("meio", "")
    return f"""opp_table: operating-points-v2 {{
    compatible = "operating-points-v2";
    {shared}
    status = "{status}";
    {extra_tab}
    opp-{piso * 10**6} {{ opp-hz = /bits/ 64 <{piso * 10**6}>; {extra_opp} }};
{meio}    opp-{teto * 10**6} {{ opp-hz = /bits/ 64 <{teto * 10**6}>; }};
}};
"""


class TestParsePass(unittest.TestCase):
    def test_policy0_endpoints_tensao_null(self):
        r = parser.parse_opp_table(tabela(), "policy0")
        self.assertEqual([o["mhz"] for o in r["opps"]], [300, 2100])
        self.assertTrue(all(o["tensao_uv"] is None for o in r["opps"]))
        self.assertTrue(all(o["opp_microvolt"] is None for o in r["opps"]))
        self.assertIs(r["authorizes"], False)
        self.assertIs(r["flashable"], False)
        self.assertEqual(r["hw_validado_pct"], 0)
        self.assertEqual(r["status"], "disabled")

    def test_policy4_e_policy7(self):
        for pol, piso, teto in (("policy4", 400, 3000), ("policy7", 1000, 3250)):
            r = parser.parse_opp_table(tabela(piso, teto), pol)
            self.assertEqual([o["mhz"] for o in r["opps"]], [piso, teto])

    def test_sem_label_e_comentarios(self):
        texto = "// desenho\n" + tabela().replace("opp_table: ", "")
        self.assertEqual(parser.parse_opp_table(texto, "policy0")["policy"],
                         "policy0")

    def test_consulta_endpoint_retorna_null(self):
        r = parser.parse_opp_table(tabela(), "policy0")
        q = parser.tensao_por_opp(r, 2100 * 10**6)
        self.assertIsNone(q["tensao_uv"])
        self.assertEqual(q["estado_tensao"], "lacuna_sem_extrapolar")

    def test_fixtures_pass(self):
        for p in (0, 4, 7):
            texto = (LANE / f"fixtures/pass-policy{p}.dtsi").read_text()
            parser.parse_opp_table(texto, f"policy{p}")


class TestParseNegativos(unittest.TestCase):
    def rejeita(self, texto, policy="policy0", codigo=None):
        with self.assertRaises(Opp11Error) as ctx:
            parser.parse_opp_table(texto, policy)
        if codigo:
            self.assertEqual(ctx.exception.codigo, codigo)

    def test_microvolt_inventado(self):
        self.rejeita(tabela(extra_opp="opp-microvolt = <800000>;"),
                     codigo="tensao_quarentena")

    def test_microvolt_zero_tambem_quarentena(self):
        self.rejeita(tabela(extra_opp="opp-microvolt = <0>;"),
                     codigo="tensao_quarentena")

    def test_intermediario_sem_coleta(self):
        meio = "    opp-1000000000 { opp-hz = /bits/ 64 <1000000000>; };\n"
        self.rejeita(tabela(meio=meio), codigo="opp_intermediario_sem_coleta")

    def test_status_okay(self):
        self.rejeita(tabela(status="okay"), codigo="status_nao_disabled")

    def test_sem_opp_shared(self):
        self.rejeita(tabela(shared=""), codigo="opp_shared_ausente")

    def test_opp_shared_com_valor(self):
        self.rejeita(tabela(shared='opp-shared = "sim";'))

    def test_prop_desconhecida_tabela(self):
        self.rejeita(tabela(extra_tab="clock-latency-ns = <1000>;"),
                     codigo="propriedade_desconhecida")

    def test_prop_desconhecida_opp(self):
        self.rejeita(tabela(extra_opp="opp-supported-hw = <1>;"),
                     codigo="propriedade_opp_desconhecida")

    def test_fora_dos_endpoints(self):
        self.rejeita(tabela(200, 2100), codigo="opp_fora_dos_endpoints")

    def test_policy_trocada(self):
        self.rejeita(tabela(), policy="policy7")

    def test_policy_tipo_errado(self):
        for pol in (0, None, True, "policy1", ""):
            self.rejeita(tabela(), policy=pol, codigo="policy_desconhecida")

    def test_ordem_invertida(self):
        self.rejeita(tabela(2100, 300),
                     codigo="opp_fora_de_ordem_ou_duplicado")

    def test_nome_diverge_hz(self):
        self.rejeita(tabela().replace("opp-300000000", "opp-301000000"),
                     codigo="opp_nome_diverge_hz")

    def test_bits32_e_sem_bits(self):
        self.rejeita(tabela().replace("/bits/ 64 <300000000>",
                                      "/bits/ 32 <300000000>"),
                     codigo="opp_hz_largura_nao_64")
        self.rejeita(tabela().replace("/bits/ 64 <300000000>", "<300000000>"),
                     codigo="opp_hz_sem_bits64")

    def test_hex_e_negativo_e_sufixo(self):
        self.rejeita(tabela().replace("<300000000>", "<0x11e1a300>"))
        self.rejeita(tabela().replace("<300000000>", "<-300000000>"))
        self.rejeita(tabela().replace("<300000000>", "<300000000UL>"))

    def test_lixo_apos_tabela_e_vazio(self):
        self.rejeita(tabela() + "lixo;\n", codigo="lixo_apos_tabela")
        for vazio in ("", "   ", None, 42, b"operating-points-v2 {}"):
            self.rejeita(vazio, codigo="entrada_vazia_ou_tipo")

    def test_duplicada_e_referencia(self):
        self.rejeita(tabela(extra_tab='status = "disabled";'),
                     codigo="propriedade_duplicada")
        self.rejeita(tabela(extra_tab="clocks = <&pll>;"))

    def test_hz_nao_multiplo_mhz(self):
        texto = tabela().replace("opp-300000000", "opp-300000001") \
                        .replace("<300000000>", "<300000001>")
        self.rejeita(texto, codigo="hz_nao_multiplo_de_mhz")

    def test_fixtures_fail_todas_rejeitadas(self):
        fails = sorted((LANE / "fixtures").glob("fail-*.dtsi"))
        self.assertGreaterEqual(len(fails), 12)
        for f in fails:
            with self.subTest(fixture=f.name):
                self.rejeita(f.read_text())


class TestSemExtrapolar(unittest.TestCase):
    def setUp(self):
        self.r = parser.parse_opp_table(tabela(), "policy0")

    def test_intermediario_nao_interpola(self):
        with self.assertRaises(Opp11Error) as ctx:
            parser.tensao_por_opp(self.r, 1000 * 10**6)
        self.assertEqual(ctx.exception.codigo, "sem_extrapolar")

    def test_fora_da_faixa_nao_extrapola(self):
        for hz in (100 * 10**6, 3000 * 10**6, 0):
            with self.assertRaises(Opp11Error):
                parser.tensao_por_opp(self.r, hz)

    def test_tipo_errado_na_consulta(self):
        for hz in ("2100000000", 2100.0, True, None):
            with self.assertRaises(Opp11Error):
                parser.tensao_por_opp(self.r, hz)


class TestCheckerManifesto(unittest.TestCase):
    def setUp(self):
        self.m = json.loads((LANE / "desenho.json").read_text())

    def test_desenho_ok(self):
        self.assertEqual(checker.check(self.m), [])

    def test_negativos_um_defeito(self):
        mutacoes = [
            lambda x: x.update(authorizes=True),
            lambda x: x.update(authorizes=0),
            lambda x: x.update(authorizes="false"),
            lambda x: x.update(flashable=True),
            lambda x: x.update(hw_validado_pct=False),
            lambda x: x.update(hw_validado_pct=1),
            lambda x: x.update(acoes_permitidas=["enable"]),
            lambda x: x["tensao"].update(tensao_uv=800000),
            lambda x: x["tensao"].update(opp_microvolt=0),
            lambda x: x["tensao"].update(extrapolar=True),
            lambda x: x["tensao"].update(interpolar=True),
            lambda x: x["policies"][0].update(teto_mhz=2200),
            lambda x: x["policies"][1].update(opp_intermediarios_mhz=[1000]),
            lambda x: x["policies"][2].update(tensao_uv=900000),
            lambda x: x.update(chave_extra=1),
            lambda x: x["gramatica"].update(status_exigido="okay"),
            lambda x: x["gramatica"].update(props_opp=["opp-hz", "opp-microvolt"]),
            lambda x: x.update(fontes=["/caminho/absoluto.md"]),
        ]
        self.assertGreaterEqual(len(mutacoes), 12)
        for i, mut in enumerate(mutacoes):
            x = copy.deepcopy(self.m)
            mut(x)
            with self.subTest(mutacao=i):
                self.assertNotEqual(checker.check(x), [])

    def test_manifesto_nao_objeto(self):
        for v in (None, [], "false", 0):
            self.assertNotEqual(checker.check(v), [])


if __name__ == "__main__":
    unittest.main()
