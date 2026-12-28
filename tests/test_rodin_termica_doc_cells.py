#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Teste da celula termica-lvts:doc (rodin 7.3, NAO-FLASHABLE).

Positivo sobre a arvore real + mutantes em memoria contra
scripts/ci/check-rodin-termica-doc.py: template de 13 linhas,
flip de defconfig, status okay, canal removido, cooling
inventado, objeto fora do build, gate ligado e wiring removido
tem que reprovar. Mutante verde aqui = checker de papel.
"""

import importlib.util
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
CHECKER = ROOT / "scripts/ci/check-rodin-termica-doc.py"


def load_checker():
    spec = importlib.util.spec_from_file_location(
        "check_rodin_termica_doc", CHECKER)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


checker = load_checker()


def real_texts():
    return {key: (ROOT / rel).read_text(encoding="utf-8")
            for key, rel in checker.FILES.items()}


class TermicaDocCellsTest(unittest.TestCase):
    def setUp(self):
        self.text = real_texts()

    def mutant(self, key, old, new):
        self.assertIn(old, self.text[key],
                      f"mutante sem alvo em {key}: {old!r}")
        mutated = dict(self.text)
        mutated[key] = self.text[key].replace(old, new, 1)
        return checker.check_texts(mutated)

    def test_arvore_real_passa(self):
        self.assertEqual(checker.check_texts(self.text), [])

    def test_doc_template_13_linhas_reprova(self):
        mutated = dict(self.text)
        mutated["doc"] = (
            "# termica-lvts\n\nNAO-FLASHABLE, HW=0.\n"
            "- compatible: `mediatek,mt6899-lvts`\n"
            "- defconfig: `# CONFIG_MTK_MT6899_LVTS_THERMAL"
            " is not set`\n"
            "- teste: `tests/test_lvts_mt6899.py`\n")
        errors = checker.check_texts(mutated)
        self.assertTrue(any(e.startswith("DOC_TEMPLATE")
                            for e in errors), errors)

    def test_doc_sem_citar_driver_reprova(self):
        errors = self.mutant("doc", "drivers/thermal/mt6899-lvts.c",
                             "drivers/thermal/outro.c")
        self.assertTrue(any("DOC_NAO_CITA" in e for e in errors),
                        errors)

    def test_flip_defconfig_reprova(self):
        errors = self.mutant(
            "defconfig",
            "# CONFIG_MTK_MT6899_LVTS_THERMAL is not set",
            "CONFIG_MTK_MT6899_LVTS_THERMAL=y")
        self.assertTrue(any("DEFCONFIG" in e for e in errors),
                        errors)

    def test_binding_status_okay_reprova(self):
        errors = self.mutant("binding", "    const: disabled",
                             "    const: okay")
        self.assertIn("BINDING_STATUS_NAO_PINADO_DISABLED", errors)

    def test_binding_prop_nova_reprova(self):
        errors = self.mutant("binding", "  status:\n",
                             "  clocks:\n    maxItems: 1\n\n"
                             "  status:\n")
        self.assertTrue(any("ALLOWLIST" in e for e in errors),
                        errors)

    def test_dt_canal_removido_reprova(self):
        errors = self.mutant("dtsi", "thermal-sensors = <&lvts 28>",
                             "thermal-sensors = <&lvts 27>")
        self.assertTrue(any(e.startswith("DTS_CANAIS")
                            for e in errors), errors)

    def test_dt_status_okay_reprova(self):
        # primeira ocorrencia apos o no lvts: troca so no bloco dele
        head, sep, tail = self.text["dtsi"].partition(
            "lvts: thermal-sensor@10315000")
        self.assertTrue(sep)
        mutated = dict(self.text)
        mutated["dtsi"] = head + sep + tail.replace(
            'status = "disabled"', 'status = "okay"', 1)
        self.assertIn("DTS_LVTS_NAO_DISABLED",
                      checker.check_texts(mutated))

    def test_dt_cooling_inventado_reprova(self):
        mutated = dict(self.text)
        mutated["dtsi"] = self.text["dtsi"] + \
            "\n&lvts { cooling-maps { }; };\n"
        self.assertIn("DTS_COOLING_INVENTADO",
                      checker.check_texts(mutated))

    def test_build_sem_objeto_reprova(self):
        errors = self.mutant("minibuild",
                             "\tdrivers/thermal/mt6899-lvts.o\n",
                             "")
        self.assertIn("BUILD_OBJETO_LVTS_FORA_DE_OBJECTS", errors)

    def test_gate_ligado_reprova(self):
        errors = self.mutant("h", ".hw_validated = false",
                             ".hw_validated = true")
        self.assertIn("DRIVER_GATE_NAO_FALSE:hw_validated", errors)

    def test_zona_okay_reprova(self):
        errors = self.mutant(
            "dtsi",
            'soc-max {\n\t\t\tstatus = "disabled";',
            'soc-max {\n\t\t\tstatus = "okay";')
        self.assertTrue(any(e.startswith("DTS_ZONAS_NAO_DISABLED")
                            for e in errors), errors)

    def test_trip_alterado_reprova(self):
        errors = self.mutant("dtsi", "temperature = <119000>",
                             "temperature = <60000>")
        self.assertIn("DTS_TRIP_VENDOR_DIVERGENTE", errors)

    def test_guarda_dtb_removida_reprova(self):
        errors = self.mutant("minibuild", "lvts_e_data|", "")
        self.assertIn("BUILD_GUARDA_DTB_LVTS_AUSENTE", errors)

    def test_wiring_removido_reprova(self):
        errors = self.mutant(
            "guardas",
            "python3 scripts/ci/check-rodin-termica-doc.py",
            "python3 scripts/ci/outro.py")
        self.assertIn("CI_GUARDAS_NAO_INVOCA_CHECKER", errors)
        errors = self.mutant(
            "lane_tests", "tests/test_rodin_termica_doc_cells.py",
            "tests/test_outro.py")
        self.assertTrue(any(e.startswith("RUN_LANE_TESTS_SEM")
                            for e in errors), errors)


if __name__ == "__main__":
    unittest.main()
