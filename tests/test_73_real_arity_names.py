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

    def test_prop_clocks_duplicada_last_wins(self):
        # 1a forma diverge (3 clocks) e some no dict; dtc fica
        # com a ultima -- tem de reprovar, nao auditar so a ultima.
        dts = GOOD.replace(
            "clocks = <&a 1>, <&b 2>, <&c>;",
            "clocks = <&a 1>, <&b 2>, <&c>, <&d 4>;\n"
            "    clocks = <&a 1>, <&b 2>, <&c>;")
        self.assertTrue(any("prop duplicada" in e
                            for e in run(dts)), run(dts))

    def test_prop_clock_names_duplicada_e_booleana(self):
        dts = GOOD.replace(
            'clock-names = "engine", "digital", "hs";',
            'clock-names = "x";\n'
            '    clock-names = "engine", "digital", "hs";')
        self.assertTrue(any("prop duplicada" in e
                            for e in run(dts)), run(dts))
        dts = GOOD.replace("clocks = <&a 1>, <&b 2>, <&c>;",
                           "clocks;")
        self.assertTrue(any("booleana" in e for e in run(dts)),
                        run(dts))

    def test_mesmo_especificador_dois_nomes_e_nome_vazio(self):
        dts = GOOD.replace("<&b 2>", "<&a 1>")
        self.assertTrue(any("especificador repetido" in e
                            for e in run(dts)), run(dts))
        dts = GOOD.replace('"digital"', '""')
        self.assertTrue(any("nome vazio" in e for e in run(dts)),
                        run(dts))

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


PROVIDERS = """
apdma: dma-controller@11300e80 { #dma-cells = <1>; status = "disabled"; };
rst: reset-controller@1000 { #reset-cells = <1>; status = "disabled"; };
scpsys: power-controller@1c001000 {
    #power-domain-cells = <1>; status = "disabled"; };
"""
CONSUMER = PROVIDERS + """
uart@11002000 {
    compatible = "mediatek,mt6899-uart";
    dmas = <&apdma 0>, <&apdma 1>;
    dma-names = "tx", "rx";
    resets = <&rst 3>;
    reset-names = "uart";
    power-domains = <&scpsys 2>;
    power-domain-names = "peri";
    status = "disabled";
};
"""


def run_drp(dts):
    errs, _ = arity.check_texts({"x.dtsi": dts}, {})
    return errs


class DmaResetPower(unittest.TestCase):
    """dmas/resets/power-domains x *-names + provider/cells."""

    def test_bom_passa(self):
        self.assertEqual(run_drp(CONSUMER), [])

    def test_anonimo_multiplo(self):
        dts = CONSUMER.replace('    dma-names = "tx", "rx";\n', "")
        self.assertTrue(any("anonimo" in e for e in run_drp(dts)),
                        run_drp(dts))

    def test_nome_duplicado_e_contagem(self):
        dts = CONSUMER.replace('"rx"', '"tx"')
        self.assertTrue(any("duplicado" in e for e in run_drp(dts)))
        dts = CONSUMER.replace(', "rx"', "")
        self.assertTrue(any("dma-names=1 != dmas=2" in e
                            for e in run_drp(dts)), run_drp(dts))

    def test_nome_orfao_e_vazio(self):
        dts = CONSUMER.replace("    resets = <&rst 3>;\n", "")
        self.assertTrue(any("reset-names sem resets" in e
                            for e in run_drp(dts)), run_drp(dts))
        dts = CONSUMER.replace('"peri"', '""')
        self.assertTrue(any("nome vazio" in e for e in run_drp(dts)))

    def test_celulas_erradas(self):
        # #dma-cells=<1>: especificador sem celula e com 2 celulas
        for bad in ("<&apdma>", "<&apdma 0 1>"):
            dts = CONSUMER.replace("<&apdma 0>", bad)
            self.assertTrue(any("celulas" in e for e in run_drp(dts)),
                            (bad, run_drp(dts)))
        dts = CONSUMER.replace("<&scpsys 2>", "<&scpsys>")
        self.assertTrue(any("#power-domain-cells" in e
                            for e in run_drp(dts)), run_drp(dts))

    def test_provider_desconhecido_ou_errado(self):
        dts = CONSUMER.replace("<&rst 3>", "<&nao_existe 3>")
        self.assertTrue(any("desconhecido" in e for e in run_drp(dts)))
        # scpsys nao e provider de resets (sem #reset-cells)
        dts = CONSUMER.replace("<&rst 3>", "<&scpsys 3>")
        self.assertTrue(any("sem #reset-cells" in e
                            for e in run_drp(dts)), run_drp(dts))
        dts = CONSUMER.replace("<&rst 3>", "<3>")
        self.assertTrue(any("sem phandle" in e for e in run_drp(dts)))

    def test_consumidor_okay_provider_disabled(self):
        # ultimo status = consumidor; providers seguem disabled
        dts = CONSUMER
        head, _, tail = dts.rpartition('status = "disabled"')
        dts = head + 'status = "okay"' + tail
        errs = run_drp(dts)
        self.assertEqual(
            sum("provider" in e and "disabled" in e for e in errs), 4,  # 2 dmas + reset + power
            errs)
        # sem status = okay (spec DT): tambem reprova
        dts2 = head + tail.replace(";", "", 1)
        self.assertTrue(any("disabled" in e for e in run_drp(dts2)))

    def test_override_habilita_provider(self):
        head, _, tail = CONSUMER.rpartition('status = "disabled"')
        dts = head + 'status = "okay"' + tail + """
&apdma { status = "okay"; };
&rst { status = "okay"; };
&scpsys { status = "okay"; };
"""
        self.assertEqual(run_drp(dts), [])


if __name__ == "__main__":
    unittest.main()
