"""Testes lane w1-73-opp (OPP/cpufreq 7.3, NAO-FLASHABLE, offline)."""
import copy
import importlib.util
import json
import pathlib
import subprocess
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
LANE = ROOT / "lab" / "swarm" / "w1-73-opp"
_spec = importlib.util.spec_from_file_location(
    "check_w1_73_opp", LANE / "check_w1_73_opp.py")
checker = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(checker)
PLANO = json.loads((LANE / "plano.json").read_text(encoding="utf-8"))


class TestW173Opp(unittest.TestCase):
    def mut(self, fn):
        plano = copy.deepcopy(PLANO)
        fn(plano)
        veredito, bloqueadores = checker.check(plano)
        self.assertEqual(veredito, checker.BLOQUEADO)
        self.assertTrue(bloqueadores)
        return bloqueadores

    def test_01_plano_canonico_passa_no_teto(self):
        veredito, bloqueadores = checker.check(copy.deepcopy(PLANO))
        self.assertEqual(veredito, checker.TETO)
        self.assertEqual(bloqueadores, [])

    def test_02_executar_true_bloqueia(self):
        self.mut(lambda p: p.update(executar=True))

    def test_03_authorizes_string_false_bloqueia(self):
        self.mut(lambda p: p.update(authorizes="false"))

    def test_04_flashable_zero_int_bloqueia(self):
        self.mut(lambda p: p.update(flashable=0))

    def test_05_hw_autorizado_bloqueia(self):
        self.mut(lambda p: p.update(hw_autorizado=True))

    def test_06_acoes_agora_bloqueia(self):
        self.mut(lambda p: p.update(acoes_agora=["enable"]))

    def test_07_opp_microvolt_inventado_bloqueia(self):
        b = self.mut(lambda p: p["policies"][0].update(opp_microvolt=800000))
        self.assertIn("policy0-opp-microvolt-inventado", b)

    def test_08_opp_intermediario_inventado_bloqueia(self):
        self.mut(lambda p: p["policies"][1].update(
            opp_intermediarios_mhz=[1500]))

    def test_09_policy_okay_bloqueia(self):
        self.mut(lambda p: p["policies"][2].update(status="okay"))

    def test_10_endpoint_alterado_bloqueia(self):
        self.mut(lambda p: p["policies"][0].update(max_mhz=2200))

    def test_11_frequencia_bool_bloqueia(self):
        self.mut(lambda p: p["policies"][0].update(min_mhz=True))

    def test_12_frequencia_negativa_bloqueia(self):
        self.mut(lambda p: p["policies"][0].update(min_mhz=-300))

    def test_13_policy_ausente_e_duplicada_bloqueia(self):
        self.mut(lambda p: p["policies"].pop())
        self.mut(lambda p: p["policies"].append(
            copy.deepcopy(p["policies"][0])))

    def test_14_cpu_supply_stub_bloqueia(self):
        self.mut(lambda p: p["policies"][0].update(cpu_supply="stub_fixo"))

    def test_15_quarentena_incompleta_bloqueia(self):
        self.mut(lambda p: p.update(
            quarentena=[q for q in p["quarentena"] if q != "flash"]))

    def test_16_bloqueio_sem_evidencia_bloqueia(self):
        self.mut(lambda p: p["bloqueios"][0].update(evidencia="false"))

    def test_17_thermal_e_lut_inventados_bloqueiam(self):
        self.mut(lambda p: p.update(thermal_zones=3))
        self.mut(lambda p: p.update(lut_csram_provada=True))

    def test_18_chave_desconhecida_e_fonte_privada_bloqueiam(self):
        self.mut(lambda p: p.update(extra=True))
        self.mut(lambda p: p.update(fontes=["/ho" + "me/x/nota.md"]))

    def test_19_vazio_e_nao_dict_bloqueiam(self):
        for ruim in ({}, [], None, "false"):
            veredito, _ = checker.check(ruim)
            self.assertEqual(veredito, checker.BLOQUEADO)

    def test_20_fixtures_e_cli_fail_closed(self):
        fixtures = sorted((LANE / "fixtures").glob("fail-*.json"))
        self.assertGreaterEqual(len(fixtures), 12)
        for fixture in fixtures:
            plano = json.loads(fixture.read_text(encoding="utf-8"))
            self.assertEqual(checker.check(plano)[0], checker.BLOQUEADO,
                             fixture.name)
        ok = subprocess.run(
            [sys.executable, str(LANE / "check_w1_73_opp.py"),
             str(LANE / "fixtures" / "pass.json")],
            capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
        self.assertIn(checker.TETO, ok.stdout)
        ruim = subprocess.run(
            [sys.executable, str(LANE / "check_w1_73_opp.py"),
             str(LANE / "fixtures" / "nao-existe.json")],
            capture_output=True, text=True)
        self.assertEqual(ruim.returncode, 3)  # leitura falha = fechado


if __name__ == "__main__":
    unittest.main()
