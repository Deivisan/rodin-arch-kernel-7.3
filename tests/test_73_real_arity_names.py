#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Mutantes fail-closed da aridade clocks/interrupts x *-names.

Cada mutante e um DTS/binding minimo em memoria: o checker tem de
reprovar todos e aprovar a forma boa (incl. o ramo condicional do
gpu: interrupt-names so no status=okay). Tambem roda na arvore
real. NAO-FLASHABLE, HW=0.
"""
import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location(
    "arity", ROOT / "scripts/check-rodin-arity-clock-irq-names.py")
arity = importlib.util.module_from_spec(spec)
spec.loader.exec_module(arity)

BIND = """properties:
  compatible:
    const: mediatek,mt6899-dsi
  interrupts:
    maxItems: 1
  clocks:
    minItems: 3
    maxItems: 3
  clock-names:
    items:
      - const: engine
      - const: digital
      - const: hs
required:
  - compatible
  - interrupts
  - clocks
  - clock-names
"""
GOOD = """dsi@1420a000 {
    compatible = "mediatek,mt6899-dsi";
    interrupts = <0 488 4>;
    clocks = <&a 1>, <&b 2>, <&c>;
    clock-names = "engine", "digital", "hs";
    status = "disabled";
};
"""


def run(dts=GOOD, bind=BIND):
    errs, _ = arity.check_texts({"x.dtsi": dts}, {"b.yaml": bind})
    return errs


class ArityNames(unittest.TestCase):
    def test_bom_passa(self):
        self.assertEqual(run(), [])

    def test_nome_sem_clock(self):
        dts = GOOD.replace('clocks = <&a 1>, <&b 2>, <&c>;\n', "")
        self.assertTrue(any("sem clocks" in e or "exigido" in e
                            for e in run(dts)), run(dts))

    def test_clock_sem_nome_exigido(self):
        dts = GOOD.replace('clock-names = "engine", "digital", "hs";\n', "")
        self.assertTrue(any("sem clock-names exigido" in e
                            for e in run(dts)), run(dts))

    def test_nome_duplicado(self):
        dts = GOOD.replace('"digital"', '"engine"')
        self.assertTrue(any("duplicado" in e for e in run(dts)), run(dts))

    def test_contagem_diverge(self):
        dts = GOOD.replace(', <&c>', "")
        self.assertTrue(run(dts))

    def test_nome_fora_dos_consts(self):
        dts = GOOD.replace('"hs"', '"pixel"')
        self.assertTrue(any("consts" in e for e in run(dts)), run(dts))

    def test_furo_binding_sem_required(self):
        # forma pre-fix do dsi: consts exatos, required sem clocks/nomes
        bind = BIND.replace("  - clocks\n  - clock-names\n", "")
        self.assertTrue(any("furo de binding" in e
                            for e in run(bind=bind)), run(bind=bind))

    def test_condicional_gpu_isento(self):
        bind = BIND.replace(
            "required:\n  - compatible\n  - interrupts\n"
            "  - clocks\n  - clock-names\n",
            "required:\n  - compatible\n  - interrupts\n"
            "allOf:\n  - if:\n      properties:\n        status:\n"
            "          const: okay\n    then:\n      required:\n"
            "        - clock-names\n")
        self.assertEqual(run(bind=bind), [])

    def test_interrupt_names_orfao_e_duplicado(self):
        dts = GOOD.replace(
            'status = "disabled";',
            'interrupt-names = "a", "a";\n    status = "disabled";')
        errs = run(dts)
        self.assertTrue(any("duplicado" in e for e in errs), errs)
        self.assertTrue(any("nao definido" in e or "!=" in e
                            for e in errs), errs)

    def test_arvore_real(self):
        dts = {str(p.relative_to(ROOT)): p.read_text()
               for p in sorted((ROOT / "arch/arm64/boot/dts/mediatek")
                               .iterdir())
               if p.suffix in (".dts", ".dtsi")}
        binds = {str(p.relative_to(ROOT)): p.read_text()
                 for p in sorted((ROOT / "Documentation/devicetree"
                                  "/bindings").rglob("*.yaml"))}
        errs, stats = arity.check_texts(dts, binds)
        self.assertEqual(errs, [])
        self.assertGreater(stats["mapped"], 20)


if __name__ == "__main__":
    unittest.main()
