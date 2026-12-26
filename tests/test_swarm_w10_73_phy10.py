"""Testes w10-73-phy10: lifecycle generic PHY 7.3, authorizes=false."""
import copy
import importlib.util
import itertools
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/w10-73-phy10"
spec_mod = importlib.util.spec_from_file_location(
    "phy10_checker", LANE / "phy10_checker.py")
checker = importlib.util.module_from_spec(spec_mod)
spec_mod.loader.exec_module(checker)
SPEC = json.loads((LANE / "spec.json").read_text(encoding="utf-8"))
OPS = {o["id"]: o for o in SPEC["operacoes"]}


class TestFixtures(unittest.TestCase):
    def test_fixtures(self):
        arquivos = sorted((LANE / "fixtures").glob("*.json"))
        self.assertGreaterEqual(len(arquivos), 13)
        self.assertEqual(len(arquivos), 47)
        for arq in arquivos:
            with self.subTest(fixture=arq.name):
                erros = checker.validar(
                    json.loads(arq.read_text(encoding="utf-8")))
                if arq.name.startswith("pass-"):
                    self.assertEqual(erros, [])
                else:
                    self.assertTrue(erros, f"{arq.name} deveria falhar")

    def test_spec_passa_e_vazio_falha(self):
        self.assertEqual(checker.validar(SPEC), [])
        for ruim in ({}, None, "false", [], 0):
            self.assertTrue(checker.validar(ruim))

    def test_cli_rc(self):
        ok = subprocess.run(
            [sys.executable, "-B", str(LANE / "phy10_checker.py")],
            capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
        self.assertIn("authorizes=false", ok.stdout)
        ruim = subprocess.run(
            [sys.executable, "-B", str(LANE / "phy10_checker.py"),
             str(LANE / "fixtures/fail-calibracao-trim-inventado.json")],
            capture_output=True, text=True)
        self.assertNotEqual(ruim.returncode, 0)


class TestIdentidadeECalibracao(unittest.TestCase):
    def test_xs_phy_nao_tphy_travado(self):
        i = SPEC["identidade_desenho"]
        self.assertEqual(i["phy_tipo"], "xs-phy")
        self.assertIs(i["phy_tphy"], False)
        self.assertIs(i["xs_phy_igual_tphy"], False)
        self.assertIsNone(i["phy_compatible"])
        self.assertIsNone(i["tphy_compatible"])

    def test_calibracao_null(self):
        cal = SPEC["calibracao"]
        for campo in ("valor", "metodo", "trim", "eye_diagram",
                      "offset", "resistencia_terminacao_ohm",
                      "slew_rate", "pre_emphasis", "tabela_fonte"):
            self.assertIsNone(cal[campo], campo)
        self.assertIs(cal["executada"], False)
        self.assertIs(cal["op_generica_calibrate_alegada"], False)
        self.assertIs(cal["de_tphy_como_xs_phy"], False)

    def test_high_speed_sem_superspeed_vbus_null(self):
        i = SPEC["identidade_desenho"]
        self.assertEqual(i["maximum_speed"], "high-speed")
        self.assertIs(i["superspeed"], False)
        self.assertEqual(i["vbus_dono"], "nenhum-ate-gate")
        self.assertIsNone(i["vbus_mv"])
        self.assertIs(i["vusb33_e_vbus"], False)


class TestCicloVida(unittest.TestCase):
    def test_ordem_e_teardown_inverso(self):
        c = SPEC["ciclo_vida"]
        self.assertEqual(c["ordem_init"], ["phy-init", "phy-power-on"])
        self.assertEqual(c["ordem_teardown"],
                         ["phy-power-off", "phy-exit"])
        self.assertIs(c["teardown_inverso_exato"], True)

    def test_fail_closed_precondicoes(self):
        c = SPEC["ciclo_vida"]
        for campo in ("power_on_sem_init", "exit_com_power_on",
                      "power_off_sem_power_on", "exit_sem_init",
                      "set_mode_com_power_on", "reset_como_calibracao",
                      "refcount_alegado"):
            self.assertIs(c[campo], False, campo)
        self.assertIsNone(c["init_count"])
        self.assertIsNone(c["power_count"])
        self.assertEqual(c["max_tentativas_automaticas"], 0)
        self.assertIsNone(c["backoff_ms"])

    def test_transicoes_e_proibidas(self):
        self.assertEqual(SPEC["transicoes"], checker.TRANSICOES)
        self.assertEqual(SPEC["proibidas"], checker.PROIBIDAS)
        self.assertFalse(set(SPEC["transicoes"]) & set(SPEC["proibidas"]))
        for t in checker.TRANSICOES:
            r = checker.phy10_transicao_permitida(t)
            self.assertTrue(r["canonica_desenho"])
            self.assertIs(r["authorizes"], False)
        for t in checker.PROIBIDAS:
            r = checker.phy10_transicao_permitida(t)
            self.assertTrue(r["proibida"])
            self.assertIs(r["authorizes"], False)


class TestOperacoes(unittest.TestCase):
    def test_ops_genericas_e_pareamento(self):
        self.assertEqual([o["id"] for o in SPEC["operacoes"]],
                         checker.ELEMENTOS)
        self.assertEqual(
            {k: OPS[k]["op_generica"] for k in checker.ELEMENTOS},
            {"phy-init": "phy_init", "phy-power-on": "phy_power_on",
             "phy-power-off": "phy_power_off", "phy-exit": "phy_exit",
             "phy-reset": "phy_reset", "phy-set-mode": "phy_set_mode"})
        self.assertEqual(OPS["phy-init"]["par"], "phy-exit")
        self.assertEqual(OPS["phy-power-on"]["par"], "phy-power-off")

    def test_todas_inertes_valores_null(self):
        for o in SPEC["operacoes"]:
            self.assertIs(o["executado"], False)
            self.assertEqual(o["estado"], "somente-desenho")
            self.assertIsNone(o["timeout_ms"])
            self.assertTrue(o["falha_quando"])
        self.assertIsNone(
            OPS["phy-init"]["valores_desenho"]["clock_hz"])
        self.assertIsNone(
            OPS["phy-power-on"]["valores_desenho"]["supply_mv"])
        self.assertIsNone(OPS["phy-set-mode"]["valores_desenho"]["modo"])
        self.assertEqual(
            checker.phy10_validar_operacoes(SPEC["operacoes"]), [])

    def test_mutacoes_falham(self):
        base = copy.deepcopy(SPEC["operacoes"])
        for oid, campo, valor in (
                ("phy-init", "clock_hz", 26000000),
                ("phy-power-on", "supply_mv", 3300),
                ("phy-set-mode", "modo", "host"),
                ("phy-reset", "polaridade", "active-low")):
            mut = copy.deepcopy(base)
            next(o for o in mut if o["id"] == oid)[
                "valores_desenho"][campo] = valor
            self.assertTrue(checker.phy10_validar_operacoes(mut), oid)
        self.assertTrue(checker.phy10_validar_operacoes([]))
        self.assertTrue(checker.phy10_validar_operacoes(base[:-1]))
        self.assertTrue(checker.phy10_validar_operacoes(base[::-1]))


class TestMatrizEAvaliacao(unittest.TestCase):
    def test_matriz_6x6_so_bp(self):
        m = SPEC["matriz_operacao_gate"]
        celulas = [m[el][g]["estado"] for el in checker.ELEMENTOS
                   for g in checker.GATES]
        self.assertEqual(len(celulas), 36)
        self.assertLessEqual(set(celulas), {"B", "P"})
        for el in checker.ELEMENTOS:
            self.assertEqual(m[el]["ok-explicito-hw"]["estado"], "B")
            self.assertEqual(m[el]["dts-73-phy-xs"]["estado"], "B")
        self.assertEqual(
            m["phy-power-on"]["calibracao-evidencia"]["estado"], "B")

    def test_gates_pendente_ou_bloqueado(self):
        self.assertEqual([g["id"] for g in SPEC["gates"]], checker.GATES)
        for g in SPEC["gates"]:
            self.assertIn(g["estado"], ("pendente", "bloqueado"))

    def test_avaliar_nunca_autoriza(self):
        for el in checker.ELEMENTOS:
            for n in range(len(checker.GATES) + 1):
                for combo in itertools.combinations(checker.GATES, n):
                    r = checker.phy10_avaliar_operacao(el, list(combo))
                    self.assertIs(r["authorizes"], False)
                    self.assertIs(r["power_authorized"], False)
        self.assertIs(checker.phy10_avaliar_operacao(
            "phy-calibrate", [])["authorizes"], False)
        self.assertIs(checker.phy10_operacao("phy-init")
                      ["authorizes"], False)
        self.assertIs(checker.phy10_operacao("xyz")["authorizes"], False)

    def test_heranca_e_evidencia_nao_sao_prova(self):
        self.assertIs(SPEC["realidade_herdada"]
                      ["heranca_como_prova_73"], False)
        self.assertEqual(SPEC["realidade_herdada"]["mt6375_tcpc"],
                         "UNBOUND")
        for chave, valor in SPEC["evidencia"].items():
            self.assertTrue(valor is False or valor is None, chave)


class TestDoc(unittest.TestCase):
    def test_doc_e_readme(self):
        doc = (ROOT / "docs/swarm/w10-73-phy10.md").read_text(
            encoding="utf-8")
        for termo in ("NAO-FLASHABLE", "HW0", "authorizes=false",
                      "XS-PHY", "TPHY", "calibracao null",
                      "36 celulas", "phy10_checker.py",
                      "w1", "w3", "w4", "w5", "w6"):
            self.assertIn(termo, doc)
        readme = (LANE / "README.md").read_text(encoding="utf-8")
        self.assertIn("authorizes=false", readme)


if __name__ == "__main__":
    unittest.main()
