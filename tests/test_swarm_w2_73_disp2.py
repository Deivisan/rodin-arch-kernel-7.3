"""Testes w2-73-disp2: checker de sequencia do painel fail-closed.

Nenhuma sequencia real e afirmada: fixtures EXTRAIDO sao sinteticas de
forma; a matriz canonica e NAO_EXTRAIDO. PASS de forma nunca autoriza
nada (verdict BLOCKED / authorizes=false / NAO-FLASHABLE / HW0).
"""
import copy
import importlib.util
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LAB = ROOT / "lab/swarm/w2-73-disp2"
CHECKER = LAB / "check_sequencia.py"
spec = importlib.util.spec_from_file_location("checker_w2_disp2", CHECKER)
checker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checker)

PASS = ["pass_null_honesto", "pass_completo_te_init_2rails_sintetico",
        "pass_minimo_sem_te_sem_init_1rail_sintetico",
        "pass_hw66_3rails_te_sem_init_sintetico"]
FAIL = {
    "fail_authorizes": "authorizes",
    "fail_verdict_desbloqueado": "BLOCKED",
    "fail_flashable": "NAO-FLASHABLE",
    "fail_hw_executado": "hw_executado",
    "fail_gate_pass_inventado": "NAO-RODADO",
    "fail_null_com_dado": "null honesto",
    "fail_extraido_parcial": "parcial",
    "fail_backlight_antes_display_on": "dcs_display_on tem de vir antes de backlight_on",
    "fail_sleep_out_antes_reset_release": "reset_release tem de vir antes de dcs_sleep_out",
    "fail_init_depois_display_on": "dcs_init tem de vir antes de dcs_display_on",
    "fail_te_flag_sem_etapa": "te_habilitado diverge",
    "fail_te_etapa_sem_flag": "te_habilitado diverge",
    "fail_rails_buraco": "rails power_on",
    "fail_rails_off_assimetrico": "rails power_off",
    "fail_total_on_errado": "total_on_us",
    "fail_atraso_critico_zero": "atraso_apos_us critico",
    "fail_etapa_duplicada": "etapa duplicada",
    "fail_etapa_desconhecida": "etapa desconhecida",
    "fail_binding_como_fonte": "binding e schema",
    "fail_datasheet_ausente_com_dado": "fonte ausente",
    "fail_sha_invalido": "sha256",
    "fail_float_atraso": "float proibido",
    "fail_chave_extra_passo": "chaves",
    "fail_painel_errado": "1220x2712",
}


def load(nome):
    return json.loads((LAB / "fixtures" / f"{nome}.json").read_text())


class TestW273Disp2(unittest.TestCase):
    def test_matriz_canonica_null_e_bloqueada(self):
        m = json.loads((LAB / "matriz.json").read_text())
        checker.validar(m)
        self.assertEqual(m["sequencia"]["estado"], "NAO_EXTRAIDO")
        self.assertIsNone(m["sequencia"]["power_on"])
        self.assertIsNone(m["proveniencia"])
        self.assertEqual(m["verdict"], "BLOCKED")
        self.assertIs(m["authorizes"], False)
        self.assertIs(m["flashable"], False)
        self.assertEqual(m["hw_executado"], 0)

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

    def test_cli_exit_codes(self):
        ok = subprocess.run([sys.executable, str(CHECKER),
                             str(LAB / "matriz.json")],
                            capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
        self.assertIn("PASS", ok.stdout)
        ruim = subprocess.run([sys.executable, str(CHECKER),
                               str(LAB / "fixtures/fail_authorizes.json")],
                              capture_output=True, text=True)
        self.assertEqual(ruim.returncode, 1)
        self.assertIn("FAIL", ruim.stdout)
        sem_args = subprocess.run([sys.executable, str(CHECKER)],
                                  capture_output=True, text=True)
        self.assertEqual(sem_args.returncode, 2)

    def test_mutacoes_fail_closed(self):
        base = load("pass_completo_te_init_2rails_sintetico")

        def troca_off(d):  # sleep-in depois do reset no power-off
            l = d["sequencia"]["power_off"]
            l[3], l[4] = l[4], l[3]

        def sem_backlight_off_primeiro(d):
            l = d["sequencia"]["power_off"]
            l[0], l[1] = l[1], l[0]

        mutacoes = [
            lambda d: d.update(authorizes=0),            # 0 nao e false
            lambda d: d["sequencia"].update(rails=True),  # bool nao e int
            lambda d: d["sequencia"].update(rails=4),     # teto de sanidade
            lambda d: d["sequencia"]["power_on"][0].update(atraso_apos_us=True),
            lambda d: d["sequencia"].update(total_off_us=1),
            lambda d: d["sequencia"].update(init_presente=False),
            lambda d: d["proveniencia"].update(metodo="medicao_hw66"),
            lambda d: d["proveniencia"].update(fonte="hw73"),
            lambda d: d.pop("gates"),
            troca_off,
            sem_backlight_off_primeiro,
        ]
        for i, fn in enumerate(mutacoes):
            with self.subTest(mutacao=i):
                d = copy.deepcopy(base)
                fn(d)
                with self.assertRaises(checker.Falha):
                    checker.validar(d)

    def test_json_estrito(self):
        with self.assertRaises(checker.Falha):
            checker.carregar('{"a": 1, "a": 2}')       # chave duplicada
        with self.assertRaises(checker.Falha):
            checker.carregar('{"a": NaN}')             # constante proibida
        with self.assertRaises(checker.Falha):
            checker.carregar("nao-json")


if __name__ == "__main__":
    unittest.main()
