#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Mutantes do checker input/haptics (NAO-FLASHABLE, HW=0).

Lane caca3-8 (checker sem teste negativo): scripts/ci/
check-rodin-input-haptics.py roda no mini-build sobre o DTS
descompilado do DTB, mas nenhum teste o exercitava -- so o
caminho PASS da arvore real. Um checker esvaziado/quebrado
sempre-verde passava no CI sem ser detectado.

Aqui cada mutante alimenta o checker via stdin (mesma interface
do mini-build) e exige rc=1 nomeando o alvo; a base limpa exige
rc=0. Glob tests/test_73_real_*.py do run-lane-tests.sh pluga
este arquivo nos dois shards sem wiring novo.
"""
import pathlib
import subprocess
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
CHECKER = ROOT / "scripts/ci/check-rodin-input-haptics.py"

BASE = """/dts-v1/;

/ {
\tgpio-keys {
\t\tcompatible = "gpio-keys";
\t\tstatus = "disabled";
\t};

\tvibrator {
\t\tcompatible = "pwm-vibrator";
\t\tstatus = "disabled";
\t};
};
"""


def run(texto):
    return subprocess.run([sys.executable, str(CHECKER)], input=texto,
                          capture_output=True, text=True, timeout=60)


class TestInputHaptics(unittest.TestCase):
    def assert_fails(self, texto, needle):
        r = run(texto)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn(needle, r.stderr)

    def test_base_limpa_passa(self):
        r = run(BASE)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("input-haptics OK", r.stdout)

    def test_mutante_gpio_keys_okay_falha(self):
        self.assert_fails(
            BASE.replace('compatible = "gpio-keys";\n\t\tstatus = "disabled";',
                         'compatible = "gpio-keys";\n\t\tstatus = "okay";'),
            "gpio-keys")

    def test_mutante_vibrator_sem_status_falha(self):
        # Sem status o OF habilita: e o furo que a contagem literal
        # de status = "okay" do mini-build nao ve.
        self.assert_fails(
            BASE.replace('compatible = "pwm-vibrator";\n\t\tstatus = "disabled";\n',
                         'compatible = "pwm-vibrator";\n'),
            "pwm-vibrator")

    def test_mutante_no_obrigatorio_ausente_falha(self):
        sem_vibrator = BASE.replace(
            '\tvibrator {\n\t\tcompatible = "pwm-vibrator";\n'
            '\t\tstatus = "disabled";\n\t};\n', "")
        self.assert_fails(sem_vibrator, "ausente")

    def test_mutante_aw86927_okay_falha(self):
        # Insere o no haptic antes do fechamento da raiz.
        com_haptic = BASE[:-3] + (
            '\thaptic {\n\t\tcompatible = "awinic,aw86927";\n'
            '\t\tstatus = "okay";\n\t};\n};\n')
        self.assert_fails(com_haptic, "awinic,aw86927")

    def test_mutante_status_do_filho_nao_salva_o_pai_falha(self):
        # status so vale no nivel direto do no alvo: filho disabled
        # nao pode mascarar pai sem status.
        texto = BASE.replace(
            'compatible = "gpio-keys";\n\t\tstatus = "disabled";',
            'compatible = "gpio-keys";\n\t\tfilho {\n'
            '\t\t\tstatus = "disabled";\n\t\t};')
        self.assert_fails(texto, "gpio-keys")

    def test_mutante_outro_vibrator_okay_falha(self):
        # Compatible *-vibrator fora da lista fechada (ex. PMIC em
        # outro .dtsi): passava habilitado sem o checker ver.
        com_outro = BASE[:-3] + (
            '\tvibrator-pmic {\n'
            '\t\tcompatible = "vendor,pmic-vibrator";\n'
            '\t\tstatus = "okay";\n\t};\n};\n')
        self.assert_fails(com_outro, "vendor,pmic-vibrator")

    def test_mutante_haptics_sem_status_falha(self):
        com_haptics = BASE[:-3] + (
            '\thaptics {\n'
            '\t\tcompatible = "vendor,haptics";\n'
            '\t};\n};\n')
        self.assert_fails(com_haptics, "vendor,haptics")

    def test_mutante_status_duplicado_falha(self):
        # OF le o primeiro status ("okay"); guardar o ultimo
        # ("disabled") mascarava o no habilitado.
        self.assert_fails(
            BASE.replace('compatible = "pwm-vibrator";\n\t\tstatus = "disabled";',
                         'compatible = "pwm-vibrator";\n\t\tstatus = "okay";'
                         '\n\t\tstatus = "disabled";'),
            "duplicada")

    def test_mutante_compatible_duplicado_falha(self):
        com_dup = BASE[:-3] + (
            '\thaptic {\n'
            '\t\tcompatible = "awinic,aw86927";\n'
            '\t\tcompatible = "vendor,generico";\n'
            '\t\tstatus = "disabled";\n\t};\n};\n')
        self.assert_fails(com_dup, "duplicada")

    def test_mutante_entrada_vazia_falha(self):
        self.assert_fails("", "ausente")


if __name__ == "__main__":
    unittest.main()
