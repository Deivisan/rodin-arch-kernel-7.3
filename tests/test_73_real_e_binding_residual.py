#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""E-BND: binding residual lvts/charger/idle-states/opp.

Arvore real tem que passar; cada mutacao (schema removido/aberto,
status fora do schema, example okay, no DTS okay, prop fora da
allowlist idle) tem que falhar nomeando o subsistema.
"""
import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "check_e_binding", ROOT / "scripts/check-rodin-e-binding-residual.py")
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check, SCHEMAS, IDLE_DTS = _mod.check, _mod.SCHEMAS, _mod.IDLE_DTS


def load_tree():
    paths = [s[1] for s in SCHEMAS] + [s[3] for s in SCHEMAS] + [IDLE_DTS]
    return {p: (ROOT / p).read_text() if (ROOT / p).is_file() else None
            for p in set(paths)}


class TestEBindingResidual(unittest.TestCase):
    def setUp(self):
        self.files = load_tree()

    def mutated(self, path, fn):
        files = dict(self.files)
        files[path] = fn(files[path])
        return check(files)

    def test_arvore_real_passa(self):
        self.assertEqual(check(self.files), [])

    def test_charger_schema_removido_falha(self):
        path = SCHEMAS[1][1]
        files = dict(self.files, **{path: None})
        self.assertTrue(any("charger" in e for e in check(files)))

    def test_opp_sem_status_no_schema_falha(self):
        errors = self.mutated(SCHEMAS[2][1],
                              lambda t: t.replace("  status:\n    const: disabled\n", ""))
        self.assertTrue(any("opp" in e and "status" in e for e in errors))

    def test_schema_aberto_falha(self):
        errors = self.mutated(
            SCHEMAS[0][1],
            lambda t: t.replace("unevaluatedProperties: false",
                                "unevaluatedProperties: true"))
        self.assertTrue(any("lvts" in e for e in errors))

    def test_example_okay_falha(self):
        errors = self.mutated(
            SCHEMAS[1][1],
            lambda t: t.replace('status = "disabled"',
                                'status = "okay"'))
        self.assertTrue(any("charger" in e for e in errors))

    def test_no_dts_okay_falha(self):
        errors = self.mutated(
            SCHEMAS[1][3],
            lambda t: t.replace('compatible = "mediatek,mt6375-chg";\n'
                                '\t\t\tstatus = "disabled";',
                                'compatible = "mediatek,mt6375-chg";\n'
                                '\t\t\tstatus = "okay";', 1))
        self.assertTrue(any("charger" in e for e in errors))

    def test_prop_dts_fora_do_schema_falha(self):
        errors = self.mutated(
            SCHEMAS[0][3],
            lambda t: t.replace('compatible = "mediatek,mt6899-lvts";',
                                'compatible = "mediatek,mt6899-lvts";\n'
                                '\t\t\tcooling-device = <1>;', 1))
        self.assertTrue(any("lvts" in e for e in errors))

    def test_idle_prop_fora_allowlist_falha(self):
        errors = self.mutated(
            IDLE_DTS,
            lambda t: t.replace('compatible = "arm,idle-state";',
                                'compatible = "arm,idle-state";\n'
                                '\t\t\t\twakeup-source;', 1))
        self.assertTrue(any("idle-states" in e for e in errors))

    def test_idle_okay_falha(self):
        def flip(text):
            i = text.index("idle-states {")
            j = text.index('status = "disabled";', i)
            return text[:j] + 'status = "okay";' + text[j + 20:]
        errors = self.mutated(IDLE_DTS, flip)
        self.assertTrue(any("idle-states" in e for e in errors))


if __name__ == "__main__":
    unittest.main()
