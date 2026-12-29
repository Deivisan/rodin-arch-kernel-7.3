#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Teste do manifesto unico de pins do defconfig (HW=0).

Exercita scripts/ci/check-rodin-defconfig-pins.py: --check PASS na
arvore real, --update deterministico/idempotente em fixture, e os
mutantes que o pin espalhado deixava passar -- em especial o flip
com a MESMA contagem (trocar y<->n entre 2 simbolos: simbolos/y/m/n
identicos, so o sha256 pega). Fail-closed: manifesto ausente,
arquivo novo sem pin, arquivo pinado sumido, schema errado.
"""
import importlib.util
import json
import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
CHECKER = ROOT / "scripts/ci/check-rodin-defconfig-pins.py"
spec = importlib.util.spec_from_file_location(
    "check_rodin_defconfig_pins", CHECKER)
pins = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pins)

DEF = "arch/arm64/configs/rodin_defconfig"
FRAG = "arch/arm64/configs/rodin-73-usb.config"
BASE = {DEF: b"CONFIG_A=y\nCONFIG_B=m\n# CONFIG_C is not set\n"
             b'CONFIG_D="x"\n',
        FRAG: b"CONFIG_E=y\n# CONFIG_F is not set\n"}


def rodar(root, *args):
    return subprocess.run(
        [sys.executable, str(CHECKER), "--root", str(root), *args],
        capture_output=True, text=True)


class TestPins(unittest.TestCase):
    def test_arvore_real_passa(self):
        r = rodar(ROOT, "--check")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("PASS defconfig-pins", r.stdout)

    def test_flip_mesma_contagem_so_sha_pega(self):
        # A=y,C=n -> A=n,C=y: todas as contagens iguais.
        mutante = dict(BASE)
        mutante[DEF] = (b"# CONFIG_A is not set\nCONFIG_B=m\n"
                        b'CONFIG_C=y\nCONFIG_D="x"\n')
        self.assertEqual(
            {k: v for k, v in pins.medir(BASE[DEF]).items()
             if k != "sha256"},
            {k: v for k, v in pins.medir(mutante[DEF]).items()
             if k != "sha256"})
        findings = pins.auditar(mutante, pins.montar(BASE))
        self.assertTrue(any("sha256" in f and DEF in f
                            for f in findings), findings)
        self.assertFalse(any(" simbolos " in f or " y " in f
                             for f in findings), findings)

    def test_flip_y_para_m_nomeia_campo(self):
        mutante = dict(BASE)
        mutante[DEF] = BASE[DEF].replace(b"CONFIG_A=y", b"CONFIG_A=m")
        findings = pins.auditar(mutante, pins.montar(BASE))
        self.assertTrue(any(" y pin=1 medido=0" in f
                            for f in findings), findings)

    def test_novo_sem_pin_e_pinado_sumido(self):
        novo = dict(BASE)
        novo["arch/arm64/configs/rodin-73-novo.config"] = b"CONFIG_G=y\n"
        self.assertTrue(any("sem pin" in f for f in
                            pins.auditar(novo, pins.montar(BASE))))
        sumido = {DEF: BASE[DEF]}
        self.assertTrue(any("ausente da arvore" in f for f in
                            pins.auditar(sumido, pins.montar(BASE))))

    def test_schema_errado_fail_closed(self):
        man = pins.montar(BASE)
        man["schema"] = "outro/v9"
        self.assertTrue(pins.auditar(BASE, man))

    def test_update_idempotente_e_check_cli(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            for rel, dados in BASE.items():
                destino = root / rel
                destino.parent.mkdir(parents=True, exist_ok=True)
                destino.write_bytes(dados)
            # sem manifesto: --check reprova (fail-closed)
            self.assertEqual(rodar(root, "--check").returncode, 1)
            self.assertEqual(rodar(root, "--update").returncode, 0)
            man = root / "data/rodin-defconfig-pins.json"
            texto1 = man.read_text()
            self.assertEqual(json.loads(texto1)["totais"]["arquivos"], 2)
            self.assertEqual(rodar(root, "--check").returncode, 0)
            # idempotente: 2o --update nao muda 1 byte
            self.assertEqual(rodar(root, "--update").returncode, 0)
            self.assertEqual(man.read_text(), texto1)
            # mutante flip mesma contagem via CLI reprova nomeando sha
            (root / DEF).write_bytes(
                b"# CONFIG_A is not set\nCONFIG_B=m\n"
                b'CONFIG_C=y\nCONFIG_D="x"\n')
            r = rodar(root, "--check")
            self.assertEqual(r.returncode, 1)
            self.assertIn("sha256", r.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=2)
