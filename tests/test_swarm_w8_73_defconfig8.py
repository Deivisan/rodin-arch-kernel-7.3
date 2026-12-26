import hashlib
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab" / "swarm" / "w8-73-defconfig8"
sys.path.insert(0, str(LANE))

from defconfig8_checker import avaliar, hash_canonico, resolver, texto_canonico  # noqa: E402
from defconfig8_policy import BLOQUEADO, CAMADAS, FINAL_EXATO, TETO  # noqa: E402


def carregar(nome):
    return json.loads((LANE / "fixtures" / f"{nome}.json").read_text())


class TestDefconfig8(unittest.TestCase):
    def test_pass_no_teto(self):
        r = avaliar(carregar("pass-composicao"))
        self.assertEqual(r["veredito"], TETO)
        self.assertEqual(r["bloqueadores"], [])
        self.assertIs(r["authorizes"], False)
        self.assertEqual(r["hw"], 0)

    def test_todas_fixtures_negativas_bloqueiam(self):
        fails = sorted((LANE / "fixtures").glob("fail-*.json"))
        self.assertGreaterEqual(len(fails), 12)
        for f in fails:
            with self.subTest(fixture=f.name):
                r = avaliar(json.loads(f.read_text()))
                self.assertEqual(r["veredito"], BLOQUEADO)
                self.assertTrue(r["bloqueadores"])

    def test_not_set_explicito_vence_y(self):
        camadas = [
            {"nome": "a", "atribuicoes": [{"simbolo": "DEVMEM", "valor": "y"}]},
            {"nome": "b", "atribuicoes": [{"simbolo": "DEVMEM", "valor": "n"}]},
        ]
        resolvido, conflitos = resolver(camadas)
        self.assertEqual(resolvido[0]["valor"], "n")
        self.assertEqual(resolvido[0]["origem"], "b")
        self.assertEqual(conflitos[0]["derrotados"], ["a"])

    def test_ausencia_nao_sobrescreve(self):
        camadas = [
            {"nome": "a", "atribuicoes": [{"simbolo": "DEVMEM", "valor": "y"}]},
            {"nome": "b", "atribuicoes": [{"simbolo": "ARM64", "valor": "y"}]},
        ]
        resolvido, conflitos = resolver(camadas)
        final = {i["simbolo"]: i["valor"] for i in resolvido}
        self.assertEqual(final["DEVMEM"], "y")
        self.assertEqual(conflitos, [])

    def test_mesmo_valor_nao_e_conflito(self):
        camadas = [
            {"nome": "a", "atribuicoes": [{"simbolo": "ARM64", "valor": "y"}]},
            {"nome": "b", "atribuicoes": [{"simbolo": "ARM64", "valor": "y"}]},
        ]
        _, conflitos = resolver(camadas)
        self.assertEqual(conflitos, [])

    def test_hash_canonico_independente(self):
        plano = carregar("pass-composicao")
        linhas = []
        for i in plano["resolvido_declarado"]:
            if i["valor"] == "n":
                linhas.append(f"# CONFIG_{i['simbolo']} is not set")
            elif i["simbolo"] == "LOCALVERSION":
                linhas.append(f'CONFIG_LOCALVERSION="{i["valor"]}"')
            else:
                linhas.append(f"CONFIG_{i['simbolo']}={i['valor']}")
        esperado = hashlib.sha256(("\n".join(linhas) + "\n").encode()).hexdigest()
        self.assertEqual(plano["hash_canonico"], esperado)

    def test_texto_canonico_ordenado_e_newline(self):
        plano = carregar("pass-composicao")
        texto = texto_canonico(plano["resolvido_declarado"])
        self.assertTrue(texto.endswith("\n"))
        simbolos = [i["simbolo"] for i in plano["resolvido_declarado"]]
        self.assertEqual(simbolos, sorted(simbolos))
        self.assertIn("# CONFIG_DEVMEM is not set", texto)

    def test_idempotencia(self):
        plano = carregar("pass-composicao")
        unico = [{"nome": "x", "atribuicoes": [
            {"simbolo": i["simbolo"], "valor": i["valor"]}
            for i in plano["resolvido_declarado"]]}]
        resolvido, conflitos = resolver(unico)
        self.assertEqual(hash_canonico(resolvido), plano["hash_canonico"])
        self.assertEqual(conflitos, [])

    def test_final_exato_e_origens(self):
        plano = carregar("pass-composicao")
        final = {i["simbolo"]: i["valor"] for i in plano["resolvido_declarado"]}
        self.assertEqual(final, FINAL_EXATO)
        origens = {i["simbolo"]: i["origem"]
                   for i in plano["resolvido_declarado"]}
        self.assertEqual(origens["DEVMEM"], "rodin-hardening")
        self.assertEqual(origens["USB_MTU3"], "rodin-hardening")
        self.assertEqual(origens["LOCALVERSION"], "rodin-selo")
        self.assertEqual([c["nome"] for c in plano["camadas"]], CAMADAS)

    def test_conflitos_pass_exatos(self):
        plano = carregar("pass-composicao")
        simbolos = [c["simbolo"] for c in plano["conflitos_declarados"]]
        self.assertEqual(simbolos, ["DEBUG_INFO", "DEVMEM",
                                    "SND_SOC_MEDIATEK", "USB_MTU3"])

    def test_matriz_consistente(self):
        matriz = json.loads((LANE / "matriz.json").read_text())
        plano = carregar("pass-composicao")
        self.assertEqual(matriz["hash_canonico_pass"], plano["hash_canonico"])
        self.assertIs(matriz["authorizes"], False)
        self.assertEqual(matriz["hw"], 0)
        self.assertGreaterEqual(len(matriz["fixtures"]), 13)

    def test_tipos_estritos(self):
        for nome in ("fail-authorizes-string-false", "fail-executar-zero",
                     "fail-hw-bool"):
            with self.subTest(fixture=nome):
                self.assertEqual(avaliar(carregar(nome))["veredito"], BLOQUEADO)

    def test_modulos_prefixo_unico(self):
        modulos = sorted(p.name for p in LANE.glob("*.py"))
        self.assertTrue(modulos)
        for m in modulos:
            self.assertTrue(m.startswith("defconfig8_"), m)

    def test_scan_lane_sem_ip_nem_home(self):
        ip = re.compile(r"\b\d{1,3}(?:\.\d{1,3}){3}\b")
        home = "/" + "home" + "/"
        arquivos = [p for p in LANE.rglob("*") if p.is_file()
                    and p.suffix in (".py", ".json", ".md", ".sh")]
        arquivos += [ROOT / "docs" / "swarm" / "w8-73-defconfig8.md",
                     Path(__file__)]
        for p in arquivos:
            texto = p.read_text(encoding="utf-8")
            with self.subTest(arquivo=p.name):
                self.assertIsNone(ip.search(texto))
                self.assertNotIn(home, texto)

    def test_plano_nao_objeto_bloqueia(self):
        self.assertEqual(avaliar([])["veredito"], BLOQUEADO)
        self.assertEqual(avaliar(None)["veredito"], BLOQUEADO)


if __name__ == "__main__":
    unittest.main()
