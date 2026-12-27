#!/usr/bin/env python3
"""Cross-check MT6899 connsys driver data against mt6899-connsys.dtsi.

The C tables and the DTS fragment are two transcriptions of the same
vendor values; this test fails if they drift, and pins the fail-closed
contract (probe refuses, no power/clock/firmware/ioremap calls).
"""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
C = (ROOT / "drivers/misc/mediatek/connectivity/mtk-connsys-mt6899.c").read_text()
H = (ROOT / "drivers/misc/mediatek/connectivity/mtk-connsys-mt6899.h").read_text()
DTSI = (ROOT / "arch/arm64/boot/dts/mediatek/mt6899-connsys.dtsi").read_text()
CONFIG = (ROOT / "arch/arm64/configs/rodin-73-connsys-driver.config").read_text()


def dts_consys_regs():
    node = DTSI.split("consys: consys@18000000 {", 1)[1].split("emi-addr", 1)[0]
    return [(int(a, 16), int(s, 16))
            for a, s in re.findall(r"<0 (0x[0-9a-f]+) 0 (0x[0-9a-f]+)>", node)]


def c_regs():
    return [(name, int(a, 16), int(s, 16)) for name, a, s in re.findall(
        r'\{\s*"([a-z0-9_]+)",\s*(0x[0-9a-f]+),\s*(0x[0-9a-f]+)\s*\}', C)]


def dts_u32(prop):
    return int(re.search(rf"{re.escape(prop)} = <(0x[0-9a-f]+)>", DTSI).group(1), 16)


def c_emi(field):
    return int(re.search(rf"\.{field} = (0x[0-9a-f]+)", C).group(1), 16)


class ConnsysMt6899(unittest.TestCase):
    def test_reg_windows_match_dts_in_order(self):
        regs = c_regs()
        self.assertEqual(len(regs), 25)
        self.assertEqual(len({r[0] for r in regs}), 25, "duplicate reg names")
        self.assertEqual([(a, s) for _, a, s in regs], dts_consys_regs())

    def test_enum_count_matches_table(self):
        ids = re.findall(r"^\t(MT6899_CONNSYS_[A-Z0-9_]+)(?: = \d+)?,?$", H, re.M)
        self.assertEqual(ids[-1], "MT6899_CONNSYS_REG_COUNT")
        self.assertEqual(len(ids) - 1, len(c_regs()))

    def test_emi_layout_matches_dts_and_invariants(self):
        self.assertEqual(c_emi("emi_size"), dts_u32("emi-size"))
        self.assertEqual(c_emi("ro_bt_size"), dts_u32("ro-bt-emi-size"))
        self.assertEqual(c_emi("ro_gps_size"), dts_u32("ro-gps-emi-size"))
        self.assertEqual(c_emi("ro_wifi_size"), dts_u32("ro-wifi-emi-size"))
        self.assertEqual(c_emi("ro_size"), dts_u32("ro-emi-size"))
        self.assertEqual(c_emi("rw_size"), dts_u32("rw-emi-size"))
        self.assertEqual(c_emi("alignment"), dts_u32("emi-alignment"))
        self.assertEqual(c_emi("max_addr"), dts_u32("emi-max-addr"))
        self.assertEqual(c_emi("ppb_offset"), dts_u32("ppb-emi-offset"))
        self.assertEqual(c_emi("ro_bt_size") + c_emi("ro_gps_size")
                         + c_emi("ro_wifi_size"), c_emi("ro_size"))
        self.assertEqual(c_emi("ro_size") + c_emi("rw_size")
                         + c_emi("alignment"), c_emi("emi_size"))

    def test_fem_ids_match_dts(self):
        dts = [(n, int(v), int(p)) for n, v, p in re.findall(
            r"(\w+): \1 \{\s*vid = <(\d+)>;\s*pid = <(\d+)>;", DTSI)]
        c = [(n, int(v), int(p)) for n, v, p in re.findall(
            r'\{\s*"([a-z0-9]+)",\s*(\d+),\s*(\d+)\s*\}', C)]
        self.assertEqual(c, dts)
        self.assertEqual(len(c), 6)

    def test_irqs_match_dts(self):
        for node, field in (("wifi: wifi@18000000", "wifi_irqs"),
                            ("bt: bt@18800000", "bt_irqs")):
            block = DTSI.split(node, 1)[1].split("status", 1)[0]
            dts = [int(x) for x in re.findall(r"GIC_SPI (\d+)", block)]
            c = [int(x) for x in re.findall(
                rf"\.{field} = \{{ (\d+), (\d+) \}}", C)[0]]
            self.assertEqual(c, dts, field)

    def test_emi_valid_guard_rejects_zero_gps_and_bad_alignment(self):
        # lane20: ro_gps zerado passava se bt+wifi somassem ro_size;
        # emi_size fora do multiplo do alignment tambem passava.
        body = C.split("mtk_connsys_mt6899_emi_valid", 1)[1]
        body = body.split("EXPORT_SYMBOL_GPL", 1)[0]
        self.assertIn("!emi->ro_gps_size", body)
        self.assertIn("emi->emi_size < emi->ro_gps_size", body)
        self.assertIn("emi->emi_size % emi->alignment", body)
        self.assertGreater(c_emi("ro_gps_size"), 0)
        self.assertEqual(c_emi("emi_size") % c_emi("alignment"), 0)
        self.assertGreaterEqual(c_emi("emi_size"), c_emi("ro_gps_size"))

    def test_fail_closed_contract(self):
        self.assertIn("return -EOPNOTSUPP", C)
        self.assertIn('"mediatek,mt6899-consys"', C)
        for banned in ("ioremap", "request_firmware", "clk_prepare",
                       "clk_enable", "pm_runtime", "request_irq",
                       "regulator_enable", "writel", "readl"):
            self.assertNotIn(banned + "(", C, banned)
        self.assertIn("# CONFIG_MTK_CONNSYS_MT6899 is not set", CONFIG)
        self.assertNotIn('status = "okay"', DTSI)


if __name__ == "__main__":
    unittest.main()
