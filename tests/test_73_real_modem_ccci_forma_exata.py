#!/usr/bin/env python3
"""Forma DT exata modem-CCCI (lane4 2246): allowlist ordenada.

Antes: prop extra (mediatek,md-*), filho sem status, compatible
com fallback, IRQ trocada, no-map no pool errado/ausente e prop
extra em override &label passavam com PASS em um ou nos dois
checkers (lista de banidos/substring). Agora cada mutante tem de
FAIL nos DOIS checkers; a arvore real segue PASS (positivo).
NAO-FLASHABLE, HW=0, sem credito.
"""
import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load(name, rel):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


DIS = load("dis_forma", "scripts/check-rodin-modem-ccci-disabled.py")
SKE = load("ske_forma", "scripts/check-rodin-modem-ccci-skeleton.py")
DTSI, RODIN = DIS.DTSI, DIS.RODIN
MUTANTS = [
    ("extra-prop", DTSI, 'compatible = "mediatek,mddriver";',
     'compatible = "mediatek,mddriver";\n\tmediatek,md-sequencer = <1>;'),
    ("filho", DTSI, 'status = "disabled";\n};\n\ndpmaif:',
     'status = "disabled";\n\tchannel@0 { compatible = '
     '"mediatek,ccci-channel"; reg = <0>; };\n};\n\ndpmaif:'),
    ("compatible-fallback", DTSI, 'compatible = "mediatek,dpmaif";',
     'compatible = "mediatek,dpmaif", "mediatek,ccci_ccif";'),
    ("irq-trocada", DTSI, "GIC_SPI 878", "GIC_SPI 999"),
    ("sram-extra", DTSI, "mediatek,sram-size = <512>;",
     "mediatek,sram-size = <512>, <1>;"),
    ("pool-extra-prop", RODIN,
     'compatible = "mediatek,dpmaif-resv-cache-mem";',
     'compatible = "mediatek,dpmaif-resv-cache-mem";\n'
     "\t\t\tmediatek,md-power = <1>;"),
    ("pool-nocache-sem-nomap", RODIN, "\t\t\tno-map;\n", ""),
    ("pool-cache-com-nomap", RODIN,
     'compatible = "mediatek,dpmaif-resv-cache-mem";',
     'compatible = "mediatek,dpmaif-resv-cache-mem";\n\t\t\tno-map;'),
    ("override-extra-prop", RODIN,
     '&ccifdriver {\n\tstatus = "disabled";\n};',
     '&ccifdriver {\n\tstatus = "disabled";\n'
     "\tmediatek,md-power = <1>;\n};"),
    ("override-filho", RODIN,
     '&dpmaif {\n\tstatus = "disabled";\n};',
     '&dpmaif {\n\tstatus = "disabled";\n'
     '\tchan { status = "disabled"; };\n};'),
]


class TestFormaExata(unittest.TestCase):
    def texts(self, rel=None, old=None, new=None):
        dis = {r: (ROOT / r).read_text()
               for r in (DTSI, RODIN) + DIS.MIRRORS}
        ske = {k: (ROOT / v).read_text()
               for k, v in SKE.PATHS.items()}
        if rel:
            self.assertIn(old, dis[rel])
            dis[rel] = dis[rel].replace(old, new, 1)
            key = "modem" if rel == DTSI else "rodin"
            ske[key] = ske[key].replace(old, new, 1)
        return dis, ske

    def test_positivo_real_passa_nos_dois(self):
        dis, ske = self.texts()
        self.assertEqual(DIS.check_texts(dis), [])
        self.assertEqual(SKE.audit_texts(ske)[0], [])

    def test_mutantes_falham_nos_dois(self):
        for name, rel, old, new in MUTANTS:
            with self.subTest(mutante=name):
                dis, ske = self.texts(rel, old, new)
                self.assertTrue(DIS.check_texts(dis), name)
                self.assertTrue(SKE.audit_texts(ske)[0], name)

    def test_binding_compatible_unico_e_consts(self):
        bind = (ROOT / "Documentation/devicetree/bindings/soc/"
                "mediatek,mt6899-ccci.yaml").read_text()
        for needle in ("maxItems: 1", "const: 0x00190000",
                       "const: 0x0050000", "- no-map",
                       "unevaluatedProperties: false",
                       "const: disabled"):
            self.assertIn(needle, bind)


if __name__ == "__main__":
    unittest.main()
