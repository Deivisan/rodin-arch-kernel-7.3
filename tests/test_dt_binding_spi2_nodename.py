#!/usr/bin/env python3
"""dt-binding fase B: nodename spi2 -> spi@11012800 (sem schema novo).

O schema existente mediatek,mt6899-spi.yaml refina
/schemas/spi/spi-controller.yaml#, cujo $nodename exige
^spi(@.*|-([0-9]|[1-9][0-9]+))?$; spi1/spi3 ja sao spi@..., so o
spi2 (fingerprint, disabled, NO ENROLL) mantinha o nome vendor
spi2@11012800 e ocupava 1 das 3 linhas da baseline dt-validate.
Renomear o no (label spi2 preservado) zera essa violacao sem criar
schema duplicado e sem flip okay. NAO-FLASHABLE, HW=0.
"""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DTSI = "arch/arm64/boot/dts/mediatek/mt6899-fingerprint.dtsi"
BASE = "scripts/ci/dt-binding-baseline.txt"
CHECKERS = [
    "scripts/check_fingerprint_disabled.py",
    "scripts/check_rodin_i2c_spi_disabled.py",
    "scripts/check-rodin-pinmux-conflitos-v2.py",
]
NODENAME = re.compile(r"^spi(@.*|-([0-9]|[1-9][0-9]+))?$")


def validate(texts):
    errs = []
    dtsi = texts.get(DTSI, "")
    if dtsi.count("spi2: spi@11012800 {") != 1:
        errs.append("spi2: spi@11012800 definido != 1x")
    if "spi2@11012800" in dtsi:
        errs.append("nodename vendor spi2@11012800 ainda no DTSI")
    block = dtsi.split("spi2: spi@11012800 {", 1)[-1].split("};", 1)[0]
    if 'status = "disabled";' not in block or '"okay"' in block:
        errs.append("spi2 nao esta disabled (fail-closed/NO ENROLL)")
    if not NODENAME.match("spi@11012800") or NODENAME.match("spi2@11012800"):
        errs.append("regex $nodename nao discrimina spi@ de spi2@")
    base = [ln for ln in texts.get(BASE, "").splitlines()
            if ln.strip() and not ln.startswith("#")]
    if any("spi2@" in ln for ln in base):
        errs.append("baseline dt-validate ainda tem a linha spi2")
    if len(base) != 2:
        errs.append(f"baseline com {len(base)} violacoes, esperado 2")
    for rel in CHECKERS:
        if "spi2@11012800" in texts.get(rel, ""):
            errs.append(f"{rel} ainda pina spi2@11012800")
        if "spi@11012800" not in texts.get(rel, ""):
            errs.append(f"{rel} nao pina spi@11012800")
    return errs


def load():
    return {rel: (ROOT / rel).read_text()
            for rel in [DTSI, BASE] + CHECKERS}


class Spi2Nodename(unittest.TestCase):
    def test_positivo(self):
        self.assertEqual(validate(load()), [])

    def test_mutantes(self):
        cases = [
            (DTSI, "spi2: spi@11012800", "spi2: spi2@11012800"),
            (DTSI, 'GIC_SPI 754 IRQ_TYPE_LEVEL_HIGH>;\n'
                   '\t\t\t#address-cells = <1>;\n'
                   '\t\t\t#size-cells = <0>;\n'
                   '\t\t\tstatus = "disabled";',
             'GIC_SPI 754 IRQ_TYPE_LEVEL_HIGH>;\n'
                   '\t\t\t#address-cells = <1>;\n'
                   '\t\t\t#size-cells = <0>;\n'
                   '\t\t\tstatus = "okay";'),
            (BASE, "mt6685@9", "spi2@11012800 x\nmt6685@9"),
            (CHECKERS[0], '"spi@11012800"', '"spi2@11012800"'),
            (CHECKERS[2], r"spi2: spi@11012800", r"spi2: spi2@11012800"),
        ]
        for rel, old, new in cases:
            texts = load()
            self.assertIn(old, texts[rel], f"mutante sem ancora {rel}")
            texts[rel] = texts[rel].replace(old, new, 1)
            self.assertTrue(validate(texts),
                            f"mutante vivo: {rel} {old!r}")


if __name__ == "__main__":
    unittest.main()
