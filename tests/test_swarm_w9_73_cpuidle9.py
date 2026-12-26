"""Testes w9-73-cpuidle9: offline, HW=0, NAO-FLASHABLE."""

import copy
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab" / "swarm" / "w9-73-cpuidle9"
sys.path.insert(0, str(LANE))

import cpuidle9_checker as checker  # noqa: E402
import cpuidle9_modelo as modelo  # noqa: E402
import cpuidle9_parsers as parsers  # noqa: E402


def spec():
    return json.loads((LANE / "spec.json").read_text(encoding="utf-8"))


class TestCpuidle9(unittest.TestCase):
    def test_spec_canonica_passa_e_bate_com_modelo(self):
        self.assertEqual(spec(), modelo.spec_canonica())
        self.assertEqual(checker.validar(spec()), [])

    def test_invariantes(self):
        s = spec()
        self.assertEqual(s["status"], "NAO-FLASHABLE")
        self.assertEqual(s["hw_validado_pct"], 0)
        self.assertIs(s["authorizes"], False)
        self.assertEqual(s["placar"], {"atual": 54, "total": 190})
        self.assertEqual(s["acoes_agora"], [])
        self.assertIn("rtcwake", s["proibidos"])

    def test_latencia_residencia_null_e_cluster_nunca_alegado(self):
        for estado in spec()["estados"]:
            self.assertIsNone(estado["latencia_saida_us"])
            self.assertIsNone(estado["residencia_minima_us"])
            self.assertIsNone(estado["psci_power_state"])
            self.assertIs(estado["cluster_power_down_alegado"], False)
            self.assertIs(estado["alegado_disponivel"], False)

    def test_matriz_12_recomputada(self):
        self.assertEqual(len(spec()["matriz"]), 12)
        self.assertEqual(spec()["matriz"], modelo.matriz())
        vereditos = [c["veredito"] for c in spec()["matriz"]]
        self.assertEqual(
            vereditos.count("bloqueado-nunca-alegado-sem-prova-hw"), 6)

    def test_fixtures_negativas_todas_falham(self):
        fixtures = sorted((LANE / "fixtures").glob("*.json"))
        self.assertGreaterEqual(len(fixtures), 12)
        for fixture in fixtures:
            dados = json.loads(fixture.read_text(encoding="utf-8"))
            self.assertTrue(checker.validar(dados), fixture.name)

    def test_vazio_e_json_invalido_rc_diferente_zero(self):
        for conteudo in ("", "   ", "{invalido", "{}"):
            with tempfile.NamedTemporaryFile(
                    "w", suffix=".json", delete=False) as tmp:
                tmp.write(conteudo)
                caminho = tmp.name
            proc = subprocess.run(
                [sys.executable, "-B", str(LANE / "cpuidle9_checker.py"),
                 "--fixture", caminho], capture_output=True, text=True)
            self.assertNotEqual(proc.returncode, 0, conteudo)
            self.assertIn(modelo.BLOQUEIO, proc.stdout)

    def test_checker_cli_spec_rc_zero(self):
        proc = subprocess.run(
            [sys.executable, "-B", str(LANE / "cpuidle9_checker.py")],
            capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, proc.stdout)
        self.assertIn(modelo.TETO, proc.stdout)

    def test_string_false_e_bool_nao_int_bloqueiam(self):
        for campo, valor in (("authorizes", "false"), ("executar", 0),
                             ("hw_validado_pct", True),
                             ("hw_validado_pct", False)):
            s = copy.deepcopy(spec())
            s[campo] = valor
            self.assertTrue(checker.validar(s), (campo, valor))

    def test_negativo_sha_malformado_rc_bloqueiam(self):
        casos = []
        s = copy.deepcopy(spec()); s["hw_validado_pct"] = -1; casos.append(s)
        s = copy.deepcopy(spec()); s["evidencia"]["sha256"] = "xyz"
        casos.append(s)
        s = copy.deepcopy(spec()); s["evidencia"]["rc"] = 2; casos.append(s)
        s = copy.deepcopy(spec()); s["evidencia"]["rc"] = True
        casos.append(s)
        for caso in casos:
            self.assertTrue(checker.validar(caso))

    def test_rtcwake_acao_e_remocao_bloqueiam(self):
        s = copy.deepcopy(spec()); s["acoes_agora"] = ["rtcwake"]
        self.assertTrue(checker.validar(s))
        s = copy.deepcopy(spec())
        s["proibidos"] = [p for p in s["proibidos"] if p != "rtcwake"]
        self.assertTrue(checker.validar(s))

    def test_parser_snapshot_vazio_e_valido(self):
        self.assertIsNone(parsers.parse_sysfs_snapshot(""))
        self.assertIsNone(parsers.parse_sysfs_snapshot("  \n"))
        estados = parsers.parse_sysfs_snapshot(
            "state0.name=WFI\nstate0.usage=10\nstate0.disable=0\n"
            "state1.name=core-down\nstate1.time=500\n")
        self.assertEqual(estados[0]["name"], "WFI")
        self.assertEqual(estados[1]["time"], 500)

    def test_parser_snapshot_erros(self):
        for texto in ("state0.usage=-1", "state0.usage=1\nstate0.usage=2",
                      "state0.campo=1", "state1.name=X",
                      "state0.disable=2", "lixo"):
            with self.assertRaises(ValueError, msg=texto):
                parsers.parse_sysfs_snapshot(texto)

    def test_parser_governors(self):
        self.assertIsNone(parsers.parse_governors(""))
        self.assertEqual(parsers.parse_governors("menu teo"),
                         ["menu", "teo"])
        for texto in ("menu menu", "menu inventado"):
            with self.assertRaises(ValueError, msg=texto):
                parsers.parse_governors(texto)

    def test_scan_lane_sem_ip_home_pycache(self):
        ip = re.compile(r"\b(?:[0-9]{1,3}\.){3}[0-9]{1,3}\b")
        for caminho in list(LANE.rglob("*")) + [ROOT / "docs/swarm/w9-73-cpuidle9.md"]:
            self.assertNotIn("__pycache__", caminho.parts)
            if caminho.is_file():
                texto = caminho.read_text(encoding="utf-8")
                self.assertIsNone(ip.search(texto), str(caminho))
                self.assertNotIn("/"+"home"+"/", texto, str(caminho))


if __name__ == "__main__":
    unittest.main()
