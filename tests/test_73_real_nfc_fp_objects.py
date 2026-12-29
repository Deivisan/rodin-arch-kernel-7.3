"""NFC+fingerprint objetos compile-only (lane noite-0621/08).

NAO-FLASHABLE, HW=0: prova a cadeia fonte->fragmento->overlay->
objeto->fora do Image, e que cada mutante (ligar simbolo, tirar
objeto, API de barramento, gate com sucesso, eSE no match...)
derruba o checker. Mutacao em memoria sobre os textos reais.
"""
import copy
import os
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
import importlib.util  # noqa: E402

_spec = importlib.util.spec_from_file_location(
    "check_rodin_nfc_fp_objects",
    os.path.join(ROOT, "scripts", "check-rodin-nfc-fp-objects.py"))
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
FILES, validate_texts = _mod.FILES, _mod.validate_texts


def baseline():
    texts = {}
    for rel in FILES:
        with open(os.path.join(ROOT, rel), encoding="utf-8") as fh:
            texts[rel] = fh.read()
    return texts


def mut(fn):
    texts = copy.deepcopy(baseline())
    fn(texts)
    return texts


class TestNfcFpObjetos(unittest.TestCase):
    def assertBad(self, texts):
        self.assertTrue(validate_texts(texts))

    def test_01_baseline_real_passa(self):
        self.assertEqual(validate_texts(baseline()), [])

    def test_02_arquivo_ausente(self):
        self.assertBad(mut(lambda t: t.pop(FILES[0])))
        self.assertBad(mut(lambda t: t.update({
            "drivers/nfc/nfc-mt6899-rodin-gate.h": ""})))
        self.assertBad(mut(lambda t: t.update({
            "drivers/input/rodin-fingerprint.c": ""})))

    def test_03_simbolo_ligado(self):
        for sym in ("NFC_MT6899_RODIN", "INPUT_RODIN_FINGERPRINT"):
            self.assertBad(mut(lambda t, s=sym: t.update({
                "arch/arm64/configs/rodin_defconfig":
                t["arch/arm64/configs/rodin_defconfig"].replace(
                    f"# CONFIG_{s} is not set", f"CONFIG_{s}=m")})))

    def test_04_default_que_liga(self):
        self.assertBad(mut(lambda t: t.update({
            "drivers/input/Kconfig.rodin-fingerprint":
            t["drivers/input/Kconfig.rodin-fingerprint"].replace(
                "\tdepends on OF", "\tdepends on OF\n\tdefault m")})))

    def test_05_objeto_fora_do_mini_build(self):
        for obj in ("drivers/nfc/nfc-mt6899-rodin.o",
                    "drivers/input/rodin-fingerprint.o"):
            self.assertBad(mut(lambda t, o=obj: t.update({
                "scripts/ci/mini-build.sh":
                t["scripts/ci/mini-build.sh"].replace(o, o + ".off")})))

    def test_06_sem_injecao_overlay(self):
        self.assertBad(mut(lambda t: t.update({
            "scripts/ci/inject_mt6899_overlay.py":
            t["scripts/ci/inject_mt6899_overlay.py"].replace(
                '"NFC_MT6899_RODIN"', '"NFC_MT6899_RODIN_X"')})))
        self.assertBad(mut(lambda t: t.update({
            "scripts/ci/inject_mt6899_overlay.py":
            t["scripts/ci/inject_mt6899_overlay.py"].replace(
                '"INPUT_RODIN_FINGERPRINT"',
                '"INPUT_RODIN_FINGERPRINT_X"')})))

    def test_07_api_de_barramento_no_esqueleto(self):
        self.assertBad(mut(lambda t: t.update({
            "drivers/nfc/nfc-mt6899-rodin.c":
            t["drivers/nfc/nfc-mt6899-rodin.c"] +
            "\nstatic int x(void) { return i2c_transfer(0, 0, 0); }\n"})))
        self.assertBad(mut(lambda t: t.update({
            "drivers/input/rodin-fingerprint.c":
            t["drivers/input/rodin-fingerprint.c"] +
            "\nstatic int y(void) { return spi_sync(0, 0); }\n"})))

    def test_08_gate_com_sucesso(self):
        self.assertBad(mut(lambda t: t.update({
            "drivers/input/rodin-fingerprint-gate.h":
            t["drivers/input/rodin-fingerprint-gate.h"].replace(
                "return -ENODEV;", "return 0;")})))

    def test_09_ese_no_match(self):
        self.assertBad(mut(lambda t: t.update({
            "drivers/nfc/nfc-mt6899-rodin.c":
            t["drivers/nfc/nfc-mt6899-rodin.c"].replace(
                '{ .compatible = RODIN_NFC_COMPAT },',
                '{ .compatible = RODIN_NFC_COMPAT },\n'
                '\t{ .compatible = "nxp,p61" },')})))

    def test_09b_gate_nfc_com_sucesso(self):
        self.assertBad(mut(lambda t: t.update({
            "drivers/nfc/nfc-mt6899-rodin-gate.h":
            t["drivers/nfc/nfc-mt6899-rodin-gate.h"].replace(
                "return -ENODEV;", "return 0;")})))

    def test_09c_probe_nfc_sem_gate(self):
        self.assertBad(mut(lambda t: t.update({
            "drivers/nfc/nfc-mt6899-rodin.c":
            t["drivers/nfc/nfc-mt6899-rodin.c"].replace(
                "return rodin_nfc_identity_gate(&data);",
                "return 0;")})))

    def test_09d_gpio_api_no_codigo(self):
        # gpio em string de propriedade/comentario e wiring
        # (gpios_described/*_gpios_props) passa no baseline;
        # token de API real no codigo nao, com ou sem chamada,
        # nos .c e nos gate headers.
        for rel in ("drivers/nfc/nfc-mt6899-rodin.c",
                    "drivers/nfc/nfc-mt6899-rodin-gate.h",
                    "drivers/input/rodin-fingerprint.c",
                    "drivers/input/rodin-fingerprint-gate.h"):
            for snippet in (
                    "\nstatic int z(void) "
                    "{ return gpio_request(1, 0); }\n",
                    "\nstatic int z(void) "
                    "{ return PTR_ERR(devm_gpiod_get(0, 0, 0)); }\n",
                    "\nstatic void *z = gpiod_set_value;\n",
                    "\nstatic struct gpio_desc *z;\n",
                    "\n#include <linux/gpio/consumer.h>\n",
                    "\nstatic int z = GPIO_ACTIVE_LOW;\n"):
                self.assertBad(mut(lambda t, r=rel, s=snippet:
                                   t.update({r: t[r] + s})))

    def test_09e_gate_nfc_fora_do_cp(self):
        self.assertBad(mut(lambda t: t.update({
            "scripts/ci/mini-build.sh":
            t["scripts/ci/mini-build.sh"].replace(
                "\tdrivers/nfc/nfc-mt6899-rodin-gate.h \\\n", "")})))

    def test_10_sem_guarda_image_ko(self):
        for needle in ('" mt6899_nfc_probe$"',
                       '" rodin_fingerprint_probe$"',
                       '"nfc-mt6899-rodin.ko"',
                       '"rodin-fingerprint.ko"'):
            self.assertBad(mut(lambda t, n=needle: t.update({
                "scripts/ci/mini-build.sh":
                t["scripts/ci/mini-build.sh"].replace(n, '"x"')})))

    def test_11_sem_not_set_estrito(self):
        self.assertBad(mut(lambda t: t.update({
            "scripts/ci/mini-build.sh":
            t["scripts/ci/mini-build.sh"].replace(
                '"# CONFIG_INPUT_RODIN_FINGERPRINT is not set"',
                '"# CONFIG_INPUT_RODIN_FINGERPRINT is not set X"')})))

    def test_12_fingerprint_fora_do_latente(self):
        self.assertBad(mut(lambda t: t.update({
            "scripts/ci/mini-build.sh":
            t["scripts/ci/mini-build.sh"].replace(
                '"INPUT_RODIN_FINGERPRINT|drivers/input/',
                '"INPUT_RODIN_FINGERPRINT_X|drivers/input/')})))

    def test_12b_latentes_50_checkpatch_74(self):
        for old, new in (("latent_esperado_all=52",
                          "latent_esperado_all=49"),
                         ("checkpatch_esperado=76",
                          "checkpatch_esperado=75")):
            self.assertBad(mut(lambda t, o=old, n=new: t.update({
                "scripts/ci/mini-build.sh":
                t["scripts/ci/mini-build.sh"].replace(o, n)})))

    def test_13_cli(self):
        cli = os.path.join(ROOT, "scripts",
                           "check-rodin-nfc-fp-objects.py")
        run = subprocess.run([sys.executable, cli, ROOT],
                             capture_output=True, text=True)
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertIn("HW=0", run.stdout)


if __name__ == "__main__":
    unittest.main()
