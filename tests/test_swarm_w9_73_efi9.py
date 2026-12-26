"""Testes da lane w9-73-efi9 (EFI stub/vars offline, presenca null)."""
import copy
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE_DIR = ROOT / "lab" / "swarm" / "w9-73-efi9"
DOC = ROOT / "docs" / "swarm" / "w9-73-efi9.md"
sys.path.insert(0, str(LANE_DIR))

import efi9_checker as checker  # noqa: E402
import efi9_policy as policy  # noqa: E402


def load_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


class TestEfi9(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.matriz = load_json(LANE_DIR / "efi9_matriz.json")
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

    def test_presenca_null_nem_true_nem_false(self):
        self.assertTrue(all(v is None
                            for v in self.matriz["presenca_real"].values()))
        for valor in (True, False):
            d = policy.build_matriz()
            d["presenca_real"]["firmware_uefi"] = valor
            self.assertNotEqual(checker.validate(d), [])

    def test_config_null_honesto(self):
        self.assertTrue(all(v is None
                            for v in self.matriz["config_73"].values()))

    def test_nunca_escrever_var_sem_excecao(self):
        pol = self.matriz["politica"]
        self.assertIs(pol["escrita_var_permitida"], False)
        self.assertIs(pol["apagar_var_permitida"], False)
        self.assertIs(pol["efivars_rw_permitido"], False)
        self.assertIs(pol["stub_como_atalho_boot_permitido"], False)
        for var in self.matriz["catalogo_vars"]:
            self.assertIs(var["escrita_permitida"], False, var["nome"])
            self.assertIs(var["leitura_real_agora"], False, var["nome"])
        self.assertEqual(self.matriz["acoes_agora"], [])
        for proibida in ("escrever-efivar", "alterar-bootnext",
                         "alterar-pk-kek-db-dbx", "montar-efivars-rw",
                         "escrita-ufs"):
            self.assertIn(proibida, self.matriz["acoes_proibidas"])

    def test_catalogo_canonico_guids_e_mascaras(self):
        catalogo = self.matriz["catalogo_vars"]
        self.assertEqual([v["nome"] for v in catalogo],
                         [v["nome"] for v in policy.CATALOGO_VARS])
        for var in catalogo:
            self.assertIn(var["guid"], (policy.GUID_GLOBAL,
                                        policy.GUID_SECURITY_DB))
            self.assertEqual(var["mascara_atributos"],
                             policy.mascara_atributos(var["atributos"]))
        por_nome = {v["nome"]: v for v in catalogo}
        self.assertEqual(por_nome["SecureBoot"]["mascara_atributos"], 6)
        self.assertEqual(por_nome["BootOrder"]["mascara_atributos"], 7)
        self.assertEqual(por_nome["db"]["guid"], policy.GUID_SECURITY_DB)

    def test_totais_e_hash_do_catalogo_recomputam(self):
        catalogo = self.matriz["catalogo_vars"]
        self.assertEqual(self.matriz["catalogo_totais"],
                         policy.catalogo_totais(catalogo))
        self.assertEqual(self.matriz["catalogo_totais"]["vars"], 9)
        self.assertEqual(self.matriz["catalogo_sha256"],
                         policy.catalogo_sha256(catalogo))
        self.assertEqual(self.matriz["catalogo_rotulo"],
                         "desenho-nao-evidencia")

    def test_stub_desenho_alinhamentos_e_nao_aplicado(self):
        stub = self.matriz["stub_desenho"]
        sec = stub["section_alignment_bytes"]
        fil = stub["file_alignment_bytes"]
        self.assertEqual(sec & (sec - 1), 0)
        self.assertEqual(fil & (fil - 1), 0)
        self.assertEqual(stub["razao_alinhamentos"], sec // fil)
        self.assertLessEqual(stub["header_teto_bytes"], sec)
        self.assertIsNone(stub["binario_sha256"])
        self.assertIsNone(stub["aplicado"])
        self.assertIs(stub["medido"], False)

    def test_fixtures_negativas_em_quantidade_e_todas_reprovam(self):
        fails = [p for p in self.fixtures if p.name.startswith("fail-")]
        self.assertGreaterEqual(len(fails), 12)
        for path in fails:
            with self.subTest(fixture=path.name):
                self.assertNotEqual(checker.validate(load_json(path)), [])

    def test_fixture_pass_passa(self):
        doc = load_json(LANE_DIR / "fixtures" / "pass-politica.json")
        self.assertEqual(checker.validate(doc), [])

    def test_rejeita_vazio_false_string_bool_int_negativo(self):
        base = policy.build_matriz()
        casos = [{}]
        d = copy.deepcopy(base); d["authorizes"] = "false"; casos.append(d)
        d = copy.deepcopy(base); d["hw"] = True; casos.append(d)
        d = copy.deepcopy(base); d["hw"] = -1; casos.append(d)
        d = copy.deepcopy(base); d["lane"] = ""; casos.append(d)
        d = copy.deepcopy(base)
        d["politica"]["escrita_var_permitida"] = "false"; casos.append(d)
        for doc in casos:
            self.assertNotEqual(checker.validate(doc), [])

    def test_rejeita_sha_guid_malformados_e_rc_nao_zero(self):
        base = policy.build_matriz()
        d = copy.deepcopy(base); d["catalogo_sha256"] = "nao-e-sha"
        self.assertNotEqual(checker.validate(d), [])
        d = copy.deepcopy(base)
        d["catalogo_vars"][0]["guid"] = "nao-e-guid"
        self.assertNotEqual(checker.validate(d), [])
        d = copy.deepcopy(base); d["rc"] = 2
        self.assertNotEqual(checker.validate(d), [])
        d = copy.deepcopy(base); d["rc"] = "0"
        self.assertNotEqual(checker.validate(d), [])

    def test_checker_cli_exit_codes(self):
        ok = subprocess.run(
            [sys.executable, "-B", str(LANE_DIR / "efi9_checker.py")],
            capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
        fail = subprocess.run(
            [sys.executable, "-B", str(LANE_DIR / "efi9_checker.py"),
             str(LANE_DIR / "fixtures" /
                 "fail-escrita-var-permitida.json")],
            capture_output=True, text=True)
        self.assertEqual(fail.returncode, 1)
        ausente = subprocess.run(
            [sys.executable, "-B", str(LANE_DIR / "efi9_checker.py"),
             str(LANE_DIR / "fixtures" / "nao-existe.json")],
            capture_output=True, text=True)
        self.assertEqual(ausente.returncode, 1)

    def test_doc_declara_limites(self):
        doc = DOC.read_text(encoding="utf-8")
        for trecho in ("NAO-FLASHABLE", "HW=0", "authorizes=false",
                       "nenhum cumprido", "54/190", "nunca escreve"):
            self.assertIn(trecho, doc)

    def test_modulos_prefixados_sem_genericos(self):
        nomes = {p.name for p in LANE_DIR.glob("*.py")}
        self.assertTrue(nomes)
        self.assertTrue(all(n.startswith("efi9_") for n in nomes))

    def test_sem_contrabando_de_ambiente_so_na_lane(self):
        # Scan somente arquivos da lane (nunca o repo inteiro).
        ip = "10" + "0."
        home = "/" + "home" + "/"
        arquivos = [p for p in LANE_DIR.rglob("*") if p.is_file()]
        arquivos += [DOC, Path(__file__)]
        self.assertTrue(arquivos)
        for path in arquivos:
            self.assertNotEqual(path.parent.name, "__py" + "cache__")
            self.assertNotEqual(path.suffix, ".pyc")
            texto = path.read_text(encoding="utf-8", errors="ignore")
            self.assertNotIn(ip, texto, str(path))
            self.assertNotIn(home, texto, str(path))


if __name__ == "__main__":
    unittest.main()
