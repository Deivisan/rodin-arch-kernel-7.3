"""Testes da lane w9-73-kexec9 (politica kexec/kdump offline)."""
import copy
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE_DIR = ROOT / "lab" / "swarm" / "w9-73-kexec9"
sys.path.insert(0, str(LANE_DIR))

import kexec9_checker as checker  # noqa: E402
import kexec9_policy as policy  # noqa: E402


def load_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


class TestKexec9(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.matriz = load_json(LANE_DIR / "kexec9_matriz.json")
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

    def test_ram_declarada_12gib(self):
        self.assertEqual(self.matriz["ram"]["declarada_mib"], 12 * 1024)
        self.assertIsNone(self.matriz["ram"]["medida_mib"])

    def test_reserva_dentro_da_faixa_e_percentual_recomputa(self):
        ck = self.matriz["crashkernel"]
        self.assertLessEqual(ck["reserva_min_mib"],
                             ck["reserva_proposta_mib"])
        self.assertLessEqual(ck["reserva_proposta_mib"],
                             ck["reserva_max_mib"])
        self.assertLessEqual(ck["reserva_max_mib"], 12288 // 16)
        self.assertEqual(ck["percentual_ram_x100"],
                         policy.percentual_x100(
                             ck["reserva_proposta_mib"], 12288))
        self.assertIsNone(ck["aplicado_mib"])
        self.assertIs(ck["medido"], False)

    def test_destino_e_config_null_honestos(self):
        self.assertTrue(all(v is None
                            for v in self.matriz["destino_real"].values()))
        self.assertTrue(all(v is None
                            for v in self.matriz["config_73"].values()))

    def test_kexec_nao_e_atalho(self):
        pol = self.matriz["politica"]
        self.assertIs(pol["atalho_flash_permitido"], False)
        self.assertIs(pol["atalho_boot_permitido"], False)
        self.assertIs(pol["assinatura_exigida"], True)
        self.assertEqual(self.matriz["acoes_agora"], [])
        for proibida in ("kexec-exec", "flash-via-kexec", "escrita-ufs"):
            self.assertIn(proibida, self.matriz["acoes_proibidas"])

    def test_cadeia_sintetica_elos_recomputam(self):
        cadeia = self.matriz["cadeia_sintetica"]
        self.assertIs(cadeia["evidencia"], False)
        anterior = policy.GENESE
        for e in cadeia["elos"]:
            self.assertEqual(e["anterior"], anterior)
            self.assertEqual(e["elo"], policy.elo(
                e["anterior"], e["papel"], e["sha256"]))
            anterior = e["elo"]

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
        casos = []
        casos.append({})
        d = copy.deepcopy(base); d["authorizes"] = "false"; casos.append(d)
        d = copy.deepcopy(base); d["hw"] = True; casos.append(d)
        d = copy.deepcopy(base); d["hw"] = -1; casos.append(d)
        d = copy.deepcopy(base); d["lane"] = ""; casos.append(d)
        for doc in casos:
            self.assertNotEqual(checker.validate(doc), [])

    def test_rejeita_sha_malformado_e_rc_nao_zero(self):
        base = policy.build_matriz()
        d = copy.deepcopy(base)
        d["cadeia_sintetica"]["elos"][0]["sha256"] = "nao-e-sha"
        self.assertNotEqual(checker.validate(d), [])
        d = copy.deepcopy(base); d["rc"] = 2
        self.assertNotEqual(checker.validate(d), [])
        d = copy.deepcopy(base); d["rc"] = "0"
        self.assertNotEqual(checker.validate(d), [])

    def test_checker_cli_exit_codes(self):
        ok = subprocess.run(
            [sys.executable, "-B", str(LANE_DIR / "kexec9_checker.py")],
            capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
        fail = subprocess.run(
            [sys.executable, "-B", str(LANE_DIR / "kexec9_checker.py"),
             str(LANE_DIR / "fixtures" / "fail-rc-nao-zero.json")],
            capture_output=True, text=True)
        self.assertEqual(fail.returncode, 1)

    def test_doc_declara_limites(self):
        doc = (ROOT / "docs" / "swarm" / "w9-73-kexec9.md").read_text(
            encoding="utf-8")
        for trecho in ("NAO-FLASHABLE", "HW=0", "authorizes=false",
                       "nenhum cumprido", "54/190"):
            self.assertIn(trecho, doc)

    def test_modulos_prefixados_sem_genericos(self):
        nomes = {p.name for p in LANE_DIR.glob("*.py")}
        self.assertTrue(nomes)
        self.assertTrue(all(n.startswith("kexec9_") for n in nomes))

    def test_sem_contrabando_de_ambiente_na_lane(self):
        ip = "10" + "0."
        home = "/" + "home" + "/"
        for path in list(LANE_DIR.rglob("*")) + [ROOT / "docs/swarm/w9-73-kexec9.md"]:
            if path.is_file():
                self.assertNotEqual(path.parent.name, "__py" + "cache__")
                texto = path.read_text(encoding="utf-8", errors="ignore")
                self.assertNotIn(ip, texto, str(path))
                self.assertNotIn(home, texto, str(path))


if __name__ == "__main__":
    unittest.main()
