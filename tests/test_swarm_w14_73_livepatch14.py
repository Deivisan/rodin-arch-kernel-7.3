"""Testes da lane w14-73-livepatch14 (desenho livepatch x kexec)."""
import copy
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE_DIR = ROOT / "lab" / "swarm" / "w14-73-livepatch14"
sys.path.insert(0, str(LANE_DIR))

import livepatch14_checker as checker  # noqa: E402
import livepatch14_policy as policy  # noqa: E402


def load_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


class TestLivepatch14(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.matriz = load_json(LANE_DIR / "livepatch14_matriz.json")
        cls.fixtures = sorted((LANE_DIR / "fixtures").glob("*.json"))

    def test_matriz_passa_no_teto_bloqueado(self):
        self.assertEqual(checker.validate(self.matriz), [])
        self.assertEqual(self.matriz["veredito"], policy.VEREDITO_TETO)

    def test_matriz_igual_ao_build(self):
        self.assertEqual(self.matriz, policy.build_matriz())

    def test_nao_flashable_hw_zero_authorizes_false(self):
        self.assertIs(self.matriz["flashable"], False)
        self.assertIs(self.matriz["authorizes"], False)
        self.assertEqual(self.matriz["hw"], 0)
        self.assertEqual(self.matriz["rc"], 0)

    def test_gates_nenhum_cumprido_e_placar_intacto(self):
        self.assertEqual([g["gate"] for g in self.matriz["gates"]],
                         ["G0", "G1", "G2", "G3", "G4", "G5"])
        self.assertTrue(all(g["estado"] == "nao-cumprido"
                            for g in self.matriz["gates"]))
        self.assertEqual(self.matriz["gates_cumpridos"], [])
        self.assertEqual(self.matriz["placar"], {"feitos": 54, "total": 190})

    def test_presenca_toda_null(self):
        self.assertTrue(self.matriz["presenca"])
        self.assertTrue(all(v is None
                            for v in self.matriz["presenca"].values()))

    def test_sem_patch_aplicado(self):
        patch = self.matriz["patch"]
        self.assertIs(patch["aplicado"], False)
        self.assertEqual(patch["quantidade_aplicada"], 0)
        self.assertIs(patch["modulo_carregado"], False)
        self.assertIs(patch["transicao_em_andamento"], False)
        for campo in ("nome", "sha256", "assinatura", "chave_publica",
                      "funcoes_alvo", "versao_base", "origem_build"):
            self.assertIsNone(patch[campo], campo)

    def test_relacao_kexec_sem_duplicar_kexec9(self):
        rel = self.matriz["relacao_kexec"]
        self.assertEqual(rel["lane_referencia"], "w9-73-kexec9")
        self.assertIs(rel["duplica_kexec9"], False)
        self.assertIs(rel["livepatch_substitui_kexec"], False)
        self.assertIs(rel["kexec_substitui_livepatch"], False)
        self.assertIs(rel["ambos_exigem_gates"], True)
        self.assertIs(rel["ambos_sao_atalho_flash"], False)
        # Nao duplica kexec9: nada de cadeia destino/crashkernel aqui.
        for chave in ("cadeia_sintetica", "crashkernel", "destino_real",
                      "ram"):
            self.assertNotIn(chave, self.matriz)

    def test_decisao_desenho_nada_autorizado(self):
        decisao = self.matriz["decisao_desenho"]
        self.assertEqual(len(decisao), len(policy.DECISAO))
        for linha, esperada in zip(decisao, policy.DECISAO):
            self.assertEqual(linha["cenario"], esperada["cenario"])
            self.assertEqual(linha["caminho_desenho"],
                             esperada["caminho_desenho"])
            self.assertIs(linha["exige_gates"], True)
            self.assertIs(linha["autorizado_agora"], False)
        por_cenario = {l["cenario"]: l for l in decisao}
        self.assertEqual(
            por_cenario["captura-de-crash-dump"]["caminho_desenho"],
            "dominio-kexec9-nao-livepatch")
        self.assertIs(
            por_cenario["correcao-funcao-isolada"]["reboot_no_desenho"],
            False)

    def test_resumo_recomputa(self):
        resumo = self.matriz["resumo"]
        self.assertEqual(resumo["cenarios"],
                         len(self.matriz["decisao_desenho"]))
        self.assertEqual(resumo["autorizados_agora"], 0)
        self.assertEqual(resumo["patches_aplicados"], 0)

    def test_politica_e_sem_acao_agora(self):
        pol = self.matriz["politica"]
        self.assertIs(pol["atalho_flash_permitido"], False)
        self.assertIs(pol["atalho_boot_permitido"], False)
        self.assertIs(pol["assinatura_exigida"], True)
        self.assertEqual(self.matriz["acoes_agora"], [])
        for proibida in ("habilitar-patch", "livepatch-como-atalho-flash",
                         "escrita-ufs"):
            self.assertIn(proibida, self.matriz["acoes_proibidas"])

    def test_fixtures_negativas_em_quantidade_e_todas_reprovam(self):
        fails = [p for p in self.fixtures if p.name.startswith("fail-")]
        self.assertGreaterEqual(len(fails), 12)
        for path in fails:
            with self.subTest(fixture=path.name):
                self.assertNotEqual(checker.validate(load_json(path)), [])

    def test_fixture_pass_passa(self):
        doc = load_json(LANE_DIR / "fixtures" / "pass-desenho.json")
        self.assertEqual(checker.validate(doc), [])

    def test_rejeita_vazio_false_string_bool_int_negativo(self):
        base = policy.build_matriz()
        casos = [{}]
        d = copy.deepcopy(base); d["authorizes"] = "false"; casos.append(d)
        d = copy.deepcopy(base); d["hw"] = True; casos.append(d)
        d = copy.deepcopy(base); d["hw"] = -1; casos.append(d)
        d = copy.deepcopy(base); d["lane"] = ""; casos.append(d)
        d = copy.deepcopy(base)
        d["patch"]["quantidade_aplicada"] = -1; casos.append(d)
        for doc in casos:
            self.assertNotEqual(checker.validate(doc), [])

    def test_rejeita_presenca_e_patch_inventados_e_rc(self):
        base = policy.build_matriz()
        d = copy.deepcopy(base); d["presenca"]["config_livepatch"] = True
        self.assertNotEqual(checker.validate(d), [])
        d = copy.deepcopy(base); d["patch"]["aplicado"] = True
        self.assertNotEqual(checker.validate(d), [])
        d = copy.deepcopy(base); d["rc"] = 2
        self.assertNotEqual(checker.validate(d), [])
        d = copy.deepcopy(base); d["rc"] = "0"
        self.assertNotEqual(checker.validate(d), [])

    def test_checker_cli_exit_codes(self):
        ok = subprocess.run(
            [sys.executable, "-B", str(LANE_DIR / "livepatch14_checker.py")],
            capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
        fail = subprocess.run(
            [sys.executable, "-B", str(LANE_DIR / "livepatch14_checker.py"),
             str(LANE_DIR / "fixtures" / "fail-patch-aplicado.json")],
            capture_output=True, text=True)
        self.assertEqual(fail.returncode, 1)

    def test_doc_declara_limites(self):
        doc = (ROOT / "docs" / "swarm" / "w14-73-livepatch14.md").read_text(
            encoding="utf-8")
        for trecho in ("NAO-FLASHABLE", "HW=0", "authorizes=false",
                       "nenhum cumprido", "54/190", "w9-73-kexec9"):
            self.assertIn(trecho, doc)

    def test_modulos_prefixados_sem_genericos(self):
        nomes = {p.name for p in LANE_DIR.glob("*.py")}
        self.assertTrue(nomes)
        self.assertTrue(all(n.startswith("livepatch14_") for n in nomes))

    def test_sem_contrabando_de_ambiente_na_lane(self):
        ip = "10" + "0."
        home = "/" + "home" + "/"
        alvos = list(LANE_DIR.rglob("*")) + [
            ROOT / "docs/swarm/w14-73-livepatch14.md",
            ROOT / "tests/test_swarm_w14_73_livepatch14.py"]
        for path in alvos:
            if path.is_file():
                self.assertNotEqual(path.parent.name, "__py" + "cache__")
                self.assertNotEqual(path.suffix, ".pyc")
                texto = path.read_text(encoding="utf-8", errors="ignore")
                self.assertNotIn(ip, texto, str(path))
                self.assertNotIn(home, texto, str(path))


if __name__ == "__main__":
    unittest.main()
