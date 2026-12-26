"""Testes w1-73-pmic: checker PMIC fail-closed (7.3, offline, stdlib).

Nenhum chip/rail/tensao real e afirmado: fixtures EXTRAIDO sao
sinteticas de forma (mt0000/vbuck_a); a matriz canonica e
NAO_EXTRAIDO. PASS de forma nunca autoriza nada (verdict BLOCKED /
authorizes=false / NAO-FLASHABLE / HW0).
"""
import copy
import importlib.util
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LAB = ROOT / "lab/swarm/w1-73-pmic"
CHECKER = LAB / "check_pmic.py"
spec = importlib.util.spec_from_file_location("checker_w1_pmic", CHECKER)
checker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checker)

PASS = ["pass_null_honesto", "pass_buck_ldo_sintetico",
        "pass_i2c_serie_sintetico", "pass_hw66_sintetico"]
FAIL = {
    "fail_authorizes": "authorizes",
    "fail_verdict_desbloqueado": "BLOCKED",
    "fail_flashable": "NAO-FLASHABLE",
    "fail_hw_executado": "hw_executado",
    "fail_gate_pass_inventado": "NAO-RODADO",
    "fail_null_com_dado": "null honesto",
    "fail_extraido_parcial": "parcial",
    "fail_chip_invalido": "fora da forma",
    "fail_barramento_invalido": "barramento",
    "fail_endereco_fora_faixa": "endereco",
    "fail_rail_duplicado": "duplicado",
    "fail_rails_desordenados": "desordenados",
    "fail_vout_default_fora": "fora de [min,max]",
    "fail_passo_nao_fecha": "passo nao fecha",
    "fail_buck_sem_queda": "sem queda",
    "fail_imax_zero": "imax_ua",
    "fail_tipo_invalido": "tipo",
    "fail_binding_como_fonte": "binding e schema",
    "fail_datasheet_ausente_com_dado": "fonte ausente",
    "fail_sha_invalido": "sha256",
    "fail_float_tensao": "float proibido",
    "fail_chave_extra_topo": "chaves",
    "fail_soc_errado": "MT6899",
}


def load(nome):
    return json.loads((LAB / "fixtures" / f"{nome}.json").read_text())


class TestW173Pmic(unittest.TestCase):
    def test_matriz_canonica_null_e_bloqueada(self):
        m = json.loads((LAB / "matriz.json").read_text())
        checker.validar(m)
        self.assertEqual(m["pmic"]["estado"], "NAO_EXTRAIDO")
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
        base = load("pass_buck_ldo_sintetico")
        mutacoes = [
            lambda d: d.update(authorizes=0),            # 0 nao e false
            lambda d: d.update(flashable="false"),       # string nao e bool
            lambda d: d["pmic"]["rails"][0].update(always_on=1),
            lambda d: d["pmic"]["rails"][0].update(imax_ua=True),
            lambda d: d["pmic"]["rails"][0].update(vout_min_uv=-1),
            lambda d: d["pmic"].update(rails=[]),
            lambda d: d["pmic"].update(endereco="5"),
            lambda d: d["proveniencia"].update(fonte="hw73"),
            lambda d: d["proveniencia"].update(metodo="medicao_hw66"),
            lambda d: d.pop("gates"),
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
