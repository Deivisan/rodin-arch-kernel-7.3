#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Mutantes do cruzamento compatibles x bindings x drivers (G1).

NAO-FLASHABLE, HW=0/190. Muta as estruturas colhidas da arvore real
e chama audit() direto: cada mutante tem que reprovar.
"""
import copy
import importlib.util
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location(
    "check_cruzamento",
    ROOT / "scripts/check-rodin-compatibles-cruzamento.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

REAL = mod.gather(ROOT)


def mutant(fn):
    lists, declared, drivers, upstream, baseline = copy.deepcopy(REAL)
    fn(lists, declared, drivers, upstream, baseline)
    return mod.audit(lists, declared, drivers, upstream, baseline)


class CruzamentoTest(unittest.TestCase):
    def test_real_passa(self):
        self.assertEqual(mod.audit(*REAL), [])

    def test_sem_fallback_mt8196_falha(self):
        def fn(lists, *_):
            for i, (f, line, comps) in enumerate(lists):
                if "mediatek,mt6991-pcie" in comps:
                    lists[i] = (f, line, ["mediatek,mt6991-pcie"])
                    break
        errs = mutant(fn)
        self.assertTrue(any("mt8196" in e for e in errs), errs)

    def test_compatible_inventado_falha(self):
        errs = mutant(lambda lists, *_: lists.append(
            ("mutante.dtsi", 1, ["mediatek,mt6899-inventado"])))
        self.assertTrue(any("inventado" in e for e in errs), errs)

    def test_binding_orfao_novo_falha(self):
        errs = mutant(lambda _l, declared, *_: declared.add(
            "focaltech,ft9999"))
        self.assertTrue(any("orfao" in e for e in errs), errs)

    def test_generico_duplicado_falha(self):
        errs = mutant(lambda lists, *_: lists.append(
            ("mutante.dtsi", 1, ["mediatek,wifi"])))
        self.assertTrue(any("mediatek,wifi" in e for e in errs), errs)

    def test_driver_sem_no_novo_falha(self):
        errs = mutant(lambda _l, _d, drivers, *_: drivers.add(
            "mediatek,mt6899-inventado"))
        self.assertTrue(any("driver sem no" in e for e in errs), errs)

    def test_syscon_em_primeira_posicao_falha(self):
        errs = mutant(lambda lists, *_: lists.append(
            ("mutante.dtsi", 1, ["syscon"])))
        self.assertTrue(any("1a posicao" in e for e in errs), errs)


if __name__ == "__main__":
    unittest.main()
