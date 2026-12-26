#!/usr/bin/env python3
"""Mutations for check-rodin-d-bindings.py (in-memory, no tempfile).

Base tree must PASS; every planted mutation must FAIL.  A
mutation that does not change the text is itself a failure,
so a stale needle can never fake a negative proof.
"""
import importlib.util
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location(
    "check_rodin_d_bindings", ROOT / "scripts/check-rodin-d-bindings.py")
chk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(chk)

CAM = "arch/arm64/boot/dts/mediatek/mt6899-camera.dtsi"
SCP = "arch/arm64/boot/dts/mediatek/mt6899-scp-sensorhub.dtsi"
NFC = "arch/arm64/boot/dts/mediatek/mt6899-nfc.dtsi"
FP = "arch/arm64/boot/dts/mediatek/mt6899-fingerprint.dtsi"
SENINF = ("Documentation/devicetree/bindings/media/"
          "mediatek,seninf-core.yaml")
SENSORHUB = ("Documentation/devicetree/bindings/iio/"
             "mediatek,mt6899-sensorhub.yaml")


def mutated(rel, old, new):
    base = (ROOT / rel).read_text()
    assert old in base, f"needle not in {rel}: {old!r}"
    changed = base.replace(old, new, 1)
    assert changed != base
    return lambda r: changed if r == rel else (
        (ROOT / r).read_text() if (ROOT / r).is_file() else None)


class TestDBindings(unittest.TestCase):
    def test_base_passes(self):
        self.assertEqual(chk.check(ROOT), [])

    def test_mutations_fail(self):
        cases = [
            # flip a node to okay (camera / sensorhub / nfc / fp)
            (CAM, 'compatible = "mediatek,mt6899-camisp";',
             'compatible = "mediatek,mt6899-camisp";\n\t\t\t'
             'status = "okay";'),
            (SCP, 'compatible = "mediatek,mt6899-sensorhub";\n\t\t'
                  'status = "disabled";',
             'compatible = "mediatek,mt6899-sensorhub";\n\t\t'
             'status = "okay";'),
            (NFC, 'compatible = "qcom,nq-nci";\n\t\treg = <0x28>;\n'
                  '\t\tstatus = "disabled";',
             'compatible = "qcom,nq-nci";\n\t\treg = <0x28>;\n'
             '\t\tstatus = "okay";'),
            (FP, 'compatible = "mediatek,goodix-fp";',
             'compatible = "mediatek,goodix-fp";\n\t\treg = <0>;'),
            # drifted vendor values
            (CAM, "interrupts = <0 353 4>;", "interrupts = <0 354 4>;"),
            (CAM, "reg = <0 0x11c28000 0 0xf00>;",
             "reg = <0 0x11c28000 0 0x1000>;"),
            (SCP, "mediatek,mbox-count = <5>;",
             "mediatek,mbox-count = <4>;"),
            (NFC, 'nxp,nfcc = "3-0028";', 'nxp,nfcc = "3-0029";'),
            (FP, "netlink-event = <29>;", "netlink-event = <30>;"),
            # unknown property smuggled into a node
            (CAM, "mediatek,cam-id = <0>;",
             "mediatek,cam-id = <0>;\n\t\t\tclocks = <&cam_clk>;"),
            # binding weakened / example enabled / prop dropped
            (SENINF, "unevaluatedProperties: false",
             "unevaluatedProperties: true"),
            (SENSORHUB, 'status = "disabled";', 'status = "okay";'),
            (SENINF, "  ranges: true\n", ""),
            (SENINF, "const: mediatek,seninf-core",
             "const: mediatek,seninf-top"),
        ]
        for rel, old, new in cases:
            with self.subTest(rel=rel, old=old[:40]):
                errs = chk.check(ROOT, read=mutated(rel, old, new))
                self.assertTrue(errs, f"mutation passed: {rel} {old!r}")

    def test_missing_binding_fails(self):
        def read(rel):
            if rel == SENSORHUB:
                return None
            p = ROOT / rel
            return p.read_text() if p.is_file() else None
        self.assertTrue(chk.check(ROOT, read=read))


if __name__ == "__main__":
    sys.exit(unittest.main())
