"""Testes w1-73-disp: checker DSI fail-closed (7.3, offline, stdlib).

Nenhum timing real e afirmado: fixtures EXTRAIDO sao sinteticas de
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
LAB = ROOT / "lab/swarm/w1-73-disp"
CHECKER = LAB / "check_dsi.py"
spec = importlib.util.spec_from_file_location("checker_w1_disp", CHECKER)
checker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checker)

PASS = ["pass_null_honesto", "pass_video_sem_dsc_sintetico",
        "pass_video_dsc_sintetico", "pass_command_te_serie_sintetico"]
FAIL = {
    "fail_authorizes": "authorizes",
    "fail_verdict_desbloqueado": "BLOCKED",
    "fail_flashable": "NAO-FLASHABLE",
    "fail_hw_executado": "hw_executado",
    "fail_gate_pass_inventado": "NAO-RODADO",
    "fail_null_com_dado": "null honesto",
    "fail_extraido_parcial": "parcial",
    "fail_pclk_nao_fecha": "millihz exato",
    "fail_lane_rate_insuficiente": "lane_rate insuficiente",
    "fail_lanes_fora_faixa": "lanes",
    "fail_te_inconsistente": "te_presente=true",
    "fail_dsc_params_sem_dsc": "dsc=false",
    "fail_chunk_errado": "chunk_size_bytes",
    "fail_razao_dsc_maior_3": "razao DSC > 3:1",
    "fail_binding_como_fonte": "binding e schema",
    "fail_datasheet_ausente_com_dado": "fonte ausente",
    "fail_sha_invalido": "sha256",
    "fail_float_refresh": "float proibido",
    "fail_chave_extra_topo": "chaves",
    "fail_painel_errado": "1220x2712",
}


def load(nome):
    return json.loads((LAB / "fixtures" / f"{nome}.json").read_text())


class TestW173Disp(unittest.TestCase):
    def test_matriz_canonica_null_e_bloqueada(self):
        m = json.loads((LAB / "matriz.json").read_text())
        checker.validar(m)
        self.assertEqual(m["dsi"]["estado"], "NAO_EXTRAIDO")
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
        base = load("pass_video_sem_dsc_sintetico")
        mutacoes = [
            lambda d: d.update(authorizes=0),          # 0 nao e false
            lambda d: d["dsi"].update(lanes=True),     # bool nao e int
            lambda d: d["dsi"]["timing"].update(hsync=0),
            lambda d: d["dsi"].update(bpc=9),
            lambda d: d["proveniencia"].update(metodo="medicao_hw66"),
            lambda d: d["proveniencia"].update(fonte="hw73"),
            lambda d: d["dsi"]["link"].update(bpp_x16=256),  # sem DSC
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
