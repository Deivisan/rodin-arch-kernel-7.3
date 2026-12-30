#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""C-BND: CCCI/consys/BT bindings disabled-only; mutations fail."""
import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location(
    "cbnd", ROOT / "scripts/check-rodin-cbnd-bindings.py")
cbnd = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cbnd)

SCHEMAS = {n: (ROOT / n).read_text() for n in cbnd.SCHEMAS}
DTS = {n: (ROOT / n).read_text() for n in cbnd.DTS_FILES}
CCCI = next(n for n in SCHEMAS if "ccci" in n)
CONSYS = next(n for n in SCHEMAS if "consys" in n)
BT = next(n for n in SCHEMAS if "bt.yaml" in n)
CONNSYS_DTS = next(n for n in DTS if "connsys" in n)
MODEM_DTS = next(n for n in DTS if "modem" in n)
RODIN_DTS = next(n for n in DTS if "rodin.dts" in n)


def run(schemas=None, dts=None):
    return cbnd.check(schemas or dict(SCHEMAS), dts or dict(DTS))


class CbndBindings(unittest.TestCase):
    def test_clean_passes(self):
        self.assertEqual(run(), [])

    def test_status_okay_enum_fails(self):
        s = dict(SCHEMAS)
        s[BT] = s[BT].replace("const: disabled", "const: okay")
        self.assertTrue(run(schemas=s))

    def test_status_not_required_fails(self):
        s = dict(SCHEMAS)
        s[CCCI] = s[CCCI].replace("  - compatible\n  - status",
                                  "  - compatible")
        self.assertTrue(run(schemas=s))

    def test_unevaluated_properties_true_fails(self):
        s = dict(SCHEMAS)
        head, sep, tail = s[CONSYS].rpartition(
            "unevaluatedProperties: false")
        assert sep
        s[CONSYS] = head + "unevaluatedProperties: true" + tail
        self.assertTrue(run(schemas=s))

    def test_arming_prop_in_schema_fails(self):
        s = dict(SCHEMAS)
        s[BT] = s[BT].replace("  status:\n    const: disabled",
                              "  clocks: true\n\n  status:\n"
                              "    const: disabled")
        self.assertTrue(run(schemas=s))

    def test_extra_compatible_fails(self):
        s = dict(SCHEMAS)
        s[CCCI] = s[CCCI].replace(
            "          - mediatek,dpmaif\n"
            "          - mediatek,dpmaif-resv-cache-mem",
            "          - mediatek,dpmaif\n"
            "          - mediatek,ccci-firmware\n"
            "          - mediatek,dpmaif-resv-cache-mem")
        self.assertTrue(run(schemas=s))

    def test_example_okay_fails(self):
        s = dict(SCHEMAS)
        s[BT] = s[BT].replace('status = "disabled";\n        };',
                              'status = "okay";\n        };')
        self.assertTrue(run(schemas=s))

    def test_missing_schema_fails(self):
        s = dict(SCHEMAS)
        del s[CONSYS]
        self.assertTrue(run(schemas=s))

    def test_dts_consys_okay_override_fails(self):
        d = dict(DTS)
        d[RODIN_DTS] = d[RODIN_DTS].replace(
            '&consys {\n\tstatus = "disabled";',
            '&consys {\n\tstatus = "okay";')
        self.assertTrue(run(dts=d))

    def test_dts_bt_okay_fails(self):
        d = dict(DTS)
        head, sep, tail = d[CONNSYS_DTS].rpartition(
            'status = "disabled";')
        d[CONNSYS_DTS] = head + 'status = "okay";' + tail
        self.assertTrue(run(dts=d))

    def test_dts_clocks_on_modem_fails(self):
        d = dict(DTS)
        d[MODEM_DTS] = d[MODEM_DTS].replace(
            'mediatek,sram-size = <512>;',
            'mediatek,sram-size = <512>;\n\tclocks = <&topckgen 1>;')
        self.assertTrue(run(dts=d))

    def test_dts_invented_gnss_node_fails(self):
        d = dict(DTS)
        d[CONNSYS_DTS] += ('\ngnss: gnss@1 {\n\tcompatible = '
                           '"mediatek,gnss";\n\tstatus = "disabled";\n};\n')
        self.assertTrue(run(dts=d))

    def test_dts_gps_emi_size_changed_fails(self):
        d = dict(DTS)
        d[CONNSYS_DTS] = d[CONNSYS_DTS].replace(
            "ro-gps-emi-size = <0x0a0000>", "ro-gps-emi-size = <0x0>")
        self.assertTrue(run(dts=d))

    def test_dts_pool_removed_fails(self):
        d = dict(DTS)
        d[RODIN_DTS] = d[RODIN_DTS].replace(
            '"mediatek,dpmaif-resv-cache-mem"', '"shared-dma-pool"')
        self.assertTrue(run(dts=d))


if __name__ == "__main__":
    unittest.main()
