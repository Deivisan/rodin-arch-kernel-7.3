"""Testes w1-73-fprint: checker fingerprint fail-closed (7.3, offline).

Nenhum vendor/GPIO/tensao real e afirmado: fixtures EXTRAIDO sao
sinteticas de forma; a matriz canonica e NAO_EXTRAIDO. PASS de forma
nunca autoriza nada (verdict BLOCKED / authorizes=false /
NAO-FLASHABLE / HW0) nem carrega dado biometrico.
"""
import copy
import importlib.util
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LAB = ROOT / "lab/swarm/w1-73-fprint"
CHECKER = LAB / "check_fprint.py"
spec = importlib.util.spec_from_file_location("checker_w1_fprint", CHECKER)
checker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checker)

PASS = ["pass_null_honesto", "pass_spi_tee_sintetico",
        "pass_i2c_sem_tee_sintetico", "pass_spi_silead_falling_sintetico"]
FAIL = {
    "fail_authorizes": "authorizes",
    "fail_verdict_desbloqueado": "BLOCKED",
    "fail_flashable": "NAO-FLASHABLE",
    "fail_hw_executado": "hw_executado",
    "fail_gate_pass_inventado": "NAO-RODADO",
    "fail_null_com_dado": "null honesto",
    "fail_extraido_parcial": "parcial",
    "fail_vendor_desconhecido": "allowlist",
    "fail_compatible_prefixo_divergente": "diverge do vendor",
    "fail_spi_e_i2c": "SPI xor I2C",
    "fail_spi_freq_alta": "spi.max_freq_hz",
    "fail_i2c_endereco_reservado": "i2c.endereco",
    "fail_gpio_duplicado": "gpio duplicado",
    "fail_irq_trigger_invalido": "irq_trigger",
    "fail_vio_maior_vdd": "vio_uv",
    "fail_tee_sem_mitee": "mitee_estado=EXTRAIDO",
    "fail_tee_uuid_invalido": "ta_uuid",
    "fail_dados_template": "proibida",
    "fail_caminho_dev": "proibida",
    "fail_binding_como_fonte": "binding e schema",
    "fail_hw73_como_fonte": "fonte ausente",
    "fail_sha_invalido": "sha256",
    "fail_float_freq": "float proibido",
    "fail_chave_extra_topo": "chaves",
}


def load(nome):
    return json.loads((LAB / "fixtures" / f"{nome}.json").read_text())


class TestW173Fprint(unittest.TestCase):
    def test_matriz_canonica_null_e_bloqueada(self):
        m = json.loads((LAB / "matriz.json").read_text())
        checker.validar(m)
        self.assertEqual(m["sensor"]["estado"], "NAO_EXTRAIDO")
        self.assertTrue(all(v is None for k, v in m["sensor"].items()
                            if k != "estado"))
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
        ruim = subprocess.run(
            [sys.executable, str(CHECKER),
             str(LAB / "fixtures/fail_authorizes.json")],
            capture_output=True, text=True)
        self.assertEqual(ruim.returncode, 1)
        self.assertIn("FAIL", ruim.stdout)
        sem_args = subprocess.run([sys.executable, str(CHECKER)],
                                  capture_output=True, text=True)
        self.assertEqual(sem_args.returncode, 2)

    def test_mutacoes_fail_closed(self):
        base = load("pass_spi_tee_sintetico")
        mutacoes = [
            lambda d: d.update(authorizes=0),            # 0 nao e false
            lambda d: d["sensor"]["spi"].update(cs=True),  # bool nao e int
            lambda d: d["sensor"]["spi"].update(mode=4),
            lambda d: d["sensor"]["gpios"]["irq"].update(linha=-1),
            lambda d: d["sensor"].update(dados_biometricos="hash"),
            lambda d: d["sensor"]["tee"].update(requerido=False),
            lambda d: d["proveniencia"].update(metodo="medicao_hw66"),
            lambda d: d["sensor"].update(barramento="usb"),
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
