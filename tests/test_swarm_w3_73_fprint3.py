"""Testes w3-73-fprint3: sequenciamento fingerprint fail-closed (7.3).

Nenhum timing/polaridade/trigger/bias real e afirmado: fixtures
EXTRAIDO sao sinteticas de forma; a matriz canonica e NAO_EXTRAIDO.
PASS de forma nunca autoriza nada (BLOCKED/authorizes=false/
NAO-FLASHABLE/HW0) nem carrega dado biometrico.
"""
import copy
import importlib.util
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LAB = ROOT / "lab/swarm/w3-73-fprint3"
CHECKER = LAB / "check_fprint3.py"
spec = importlib.util.spec_from_file_location("checker_w3_fprint3", CHECKER)
checker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checker)

PASS = ["pass_null_honesto", "pass_wake_falling_sintetico",
        "pass_sem_wake_rising_sintetico",
        "pass_wake_level_low_teto_sintetico"]
FAIL = {
    "fail_authorizes": "authorizes",
    "fail_verdict_desbloqueado": "BLOCKED",
    "fail_flashable": "NAO-FLASHABLE",
    "fail_hw_executado": "hw_executado",
    "fail_gate_pass_inventado": "NAO-RODADO",
    "fail_null_com_dado": "null honesto",
    "fail_extraido_parcial": "parcial",
    "fail_power_on_irq_cedo": "power_on",
    "fail_power_on_passo_faltando": "power_on",
    "fail_power_off_vdd_primeiro": "power_off",
    "fail_reset_polaridade_invalida": "polaridade",
    "fail_pulso_zero": "pulso_us",
    "fail_espera_menor_pulso": "espera_pronto_us",
    "fail_total_acima_teto": "teto",
    "fail_trigger_invalido": "trigger",
    "fail_debounce_alto": "debounce_us",
    "fail_wake_sem_irq_capaz": "wake_capable",
    "fail_wake_sem_vdd_suspend": "manter_vdd_suspend",
    "fail_wake_fonte_errada": "fonte=irq",
    "fail_bias_incoerente_trigger": "irq_bias_default",
    "fail_bias_sleep_some_com_wake": "irq_bias_sleep",
    "fail_pinctrl_estado_errado": "pinctrl",
    "fail_autosuspend_mata_irq_wake": "manter_irq_ativo",
    "fail_atraso_sem_autosuspend": "atraso_ms null",
    "fail_atraso_curto": "atraso_ms",
    "fail_dados_template": "proibida",
    "fail_caminho_dev": "proibida",
    "fail_binding_como_fonte": "binding e schema",
    "fail_hw73_como_fonte": "fonte ausente",
    "fail_metodo_divergente": "metodo",
    "fail_sha_invalido": "sha256",
    "fail_float_pulso": "float proibido",
    "fail_chave_extra_topo": "chaves",
}


def load(nome):
    return json.loads((LAB / "fixtures" / f"{nome}.json").read_text())


class TestW373Fprint3(unittest.TestCase):
    def test_matriz_canonica_null_e_bloqueada(self):
        m = json.loads((LAB / "matriz.json").read_text())
        checker.validar(m)
        self.assertEqual(m["sequencia"]["estado"], "NAO_EXTRAIDO")
        self.assertTrue(all(v is None for k, v in m["sequencia"].items()
                            if k != "estado"))
        self.assertIsNone(m["proveniencia"])
        self.assertEqual(m["verdict"], "BLOCKED")
        self.assertIs(m["authorizes"], False)
        self.assertIs(m["flashable"], False)
        self.assertEqual(m["hw_executado"], 0)
        self.assertTrue(all(v == "NAO-RODADO" for v in m["gates"].values()))

    def test_fixtures_pass(self):
        for nome in PASS:
            with self.subTest(nome=nome):
                checker.validar(load(nome))

    def test_fixtures_fail_com_motivo(self):
        for nome, trecho in FAIL.items():
            with self.subTest(nome=nome):
                with self.assertRaises(checker.Falha) as ctx:
                    checker.validar(load(nome))
                self.assertIn(trecho, str(ctx.exception))

    def test_minimo_12_fixtures_e_sem_orfa(self):
        arquivos = {p.stem for p in (LAB / "fixtures").glob("*.json")}
        self.assertGreaterEqual(len(arquivos), 12)
        self.assertEqual(arquivos, set(PASS) | set(FAIL))

    def test_fixtures_uma_linha(self):
        for p in (LAB / "fixtures").glob("*.json"):
            with self.subTest(arquivo=p.name):
                self.assertEqual(p.read_text().count("\n"), 1)

    def test_cli_exit_codes(self):
        ok = subprocess.run([sys.executable, str(CHECKER),
                             str(LAB / "matriz.json")],
                            capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
        self.assertIn("PASS", ok.stdout)
        ruim = subprocess.run(
            [sys.executable, str(CHECKER),
             str(LAB / "fixtures/fail_power_on_irq_cedo.json")],
            capture_output=True, text=True)
        self.assertEqual(ruim.returncode, 1)
        self.assertIn("FAIL", ruim.stdout)
        sem_args = subprocess.run([sys.executable, str(CHECKER)],
                                  capture_output=True, text=True)
        self.assertEqual(sem_args.returncode, 2)

    def test_mutacoes_fail_closed(self):
        base = load("pass_wake_falling_sintetico")
        mutacoes = [
            lambda d: d.update(authorizes=0),              # 0 nao e false
            lambda d: d["sequencia"]["reset"].update(pulso_us=True),
            lambda d: d["sequencia"].update(
                power_on=list(reversed(d["sequencia"]["power_on"]))),
            lambda d: d["sequencia"]["power_off"].append("irq_disable"),
            lambda d: d["sequencia"]["wakeup"].update(habilitado=False),
            lambda d: d["sequencia"]["pinctrl"].update(
                irq_bias_sleep="pull_down"),
            lambda d: d["sequencia"]["runtime_pm"].update(atraso_ms=60001),
            lambda d: d["sequencia"].update(dados_biometricos="hash"),
            lambda d: d["proveniencia"].update(fonte="datasheet"),
            lambda d: d.pop("gates"),
            lambda d: d.update(lane="w1-73-fprint"),
        ]
        for i, fn in enumerate(mutacoes):
            with self.subTest(mutacao=i):
                d = copy.deepcopy(base)
                fn(d)
                with self.assertRaises(checker.Falha):
                    checker.validar(d)

    def test_sem_wake_bias_sleep_tem_de_ser_none(self):
        base = load("pass_sem_wake_rising_sintetico")
        d = copy.deepcopy(base)
        d["sequencia"]["pinctrl"]["irq_bias_sleep"] = "pull_down"
        with self.assertRaises(checker.Falha):
            checker.validar(d)
        d = copy.deepcopy(base)
        d["sequencia"]["wakeup"]["manter_vdd_suspend"] = True
        with self.assertRaises(checker.Falha):
            checker.validar(d)

    def test_json_estrito(self):
        with self.assertRaises(checker.Falha):
            checker.carregar('{"a": 1, "a": 2}')       # chave duplicada
        with self.assertRaises(checker.Falha):
            checker.carregar('{"a": Infinity}')        # constante proibida
        with self.assertRaises(checker.Falha):
            checker.carregar("nao-json")


if __name__ == "__main__":
    unittest.main()
