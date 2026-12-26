#!/usr/bin/env python3
# Fail-closed consistency checks for MT6899 cpufreq-hw driver data.
# NAO-FLASHABLE: proves source consistency only, no hardware claim.
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
DRIVER = (ROOT / "drivers/cpufreq/mediatek-cpufreq-hw.c").read_text()
DTSI = (ROOT / "arch/arm64/boot/dts/mediatek/mt6899-opp-cpufreq.dtsi").read_text()
BINDING = (ROOT / "Documentation/devicetree/bindings/cpufreq"
           / "mediatek,mt6899-cpufreq-hw.yaml").read_text()


def variant_block(name):
    m = re.search(name + r"\s*=\s*\{(.*?)\n\};", DRIVER, re.S)
    assert m, name
    return m.group(1)


class Mt6899Variant(unittest.TestCase):
    def test_offsets_match_vendor_and_fit_domain(self):
        blk = variant_block("cpufreq_mtk_mt6899_variant")
        offs = dict(re.findall(r"\[(REG_\w+)\]\s*=\s*(0x[0-9a-f]+)", blk))
        self.assertEqual(
            {k: int(v, 16) for k, v in offs.items()},
            {"REG_FREQ_LUT_TABLE": 0x0, "REG_FREQ_ENABLE": 0x84,
             "REG_FREQ_PERF_STATE": 0x88, "REG_FREQ_HW_STATE": 0x8C,
             "REG_EM_POWER_TBL": 0x90, "REG_FREQ_LATENCY": 0x114})
        # Every register must lie inside one 0x120 domain bank;
        # EM table holds up to 32 rows of 4 bytes from 0x90.
        for v in offs.values():
            self.assertLess(int(v, 16), 0x120)
        self.assertLessEqual(0x90 + 32 * 4, 0x120)

    def test_flags(self):
        blk = variant_block("cpufreq_mtk_mt6899_variant")
        self.assertIn(".perf_state_is_freq = true", blk)
        self.assertIn(".no_cpu_supply = true", blk)
        self.assertNotIn("is_hybrid_dvfs = true", blk)

    def test_compatible_everywhere(self):
        for text in (DRIVER, DTSI, BINDING):
            self.assertIn("mediatek,mt6899-cpufreq-hw", text)
        self.assertIn("&cpufreq_mtk_mt6899_variant", DRIVER)

    def test_three_domains_disabled(self):
        self.assertEqual(DTSI.count('status = "disabled"'),
                         DTSI.count("status ="))
        for addr in ("0x0c0dd360", "0x0c0dd480", "0x0c0dd5a0",
                     "0x0c068200", "0x0c068220", "0x0c0de474"):
            self.assertIn(addr, DTSI)
        code = re.sub(r"/\*.*?\*/", "", DTSI, flags=re.S)
        self.assertNotIn('"okay"', code)

    def test_no_invented_opp(self):
        code = re.sub(r"/\*.*?\*/", "", DTSI, flags=re.S)
        self.assertNotRegex(code, r"operating-points|opp-hz\s*=")


if __name__ == "__main__":
    unittest.main()
