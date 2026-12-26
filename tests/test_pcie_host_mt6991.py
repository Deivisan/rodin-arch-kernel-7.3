#!/usr/bin/env python3
"""Fail-closed contract for patch 0126 (mt6991 PCIe host data).

Cross-checks the patch against the DTS lane facts: compatible
mediatek,mt6991-pcie, vendor reset-names "mac"/"phy", SYS_CLK_RDY
10us from vendor pre_init, power_up refusing with -EOPNOTSUPP and
zero register writes in the added code.
"""
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
PATCH = ROOT / "patches/rodin/0126-pci-mediatek-gen3-mt6991-host-data.patch"
CONFIG = ROOT / "arch/arm64/configs/rodin-73-pcie-host.config"


def added_lines():
    return [
        line[1:]
        for line in PATCH.read_text().splitlines()
        if line.startswith("+") and not line.startswith("+++")
    ]


class PcieHostMt6991(unittest.TestCase):
    def test_patch_is_real_format_patch(self):
        text = PATCH.read_text()
        self.assertIn("diff --git a/drivers/pci/controller/pcie-mediatek-gen3.c", text)
        self.assertIn("Signed-off-by:", text)

    def test_compatible_reserved_once(self):
        hits = [l for l in added_lines() if '"mediatek,mt6991-pcie"' in l]
        self.assertEqual(len(hits), 1)
        self.assertIn("mtk_pcie_soc_mt6991", hits[0])

    def test_power_up_fails_closed(self):
        body = "\n".join(added_lines())
        self.assertIn("mtk_pcie_mt6991_power_up", body)
        self.assertIn("return -EOPNOTSUPP;", body)
        self.assertNotIn("mtk_pcie_power_up,", body.replace(
            "mtk_pcie_mt6991_power_up,", ""))

    def test_no_register_writes(self):
        for line in added_lines():
            self.assertIsNone(
                re.search(r"\b(writel|writew|writeb|ioremap|clk_prepare|"
                          r"reset_control_deassert|phy_power_on)\b", line),
                line)

    def test_vendor_data_values(self):
        body = "\n".join(added_lines())
        self.assertIn('.id[0] = "phy"', body)
        self.assertIn(".num_resets = 1", body)
        self.assertIn(".sys_clk_rdy_time_us = 10", body)

    def test_config_module_only(self):
        cfg = CONFIG.read_text()
        self.assertIn("CONFIG_PCIE_MEDIATEK_GEN3=m", cfg)
        self.assertNotIn("CONFIG_PCIE_MEDIATEK_GEN3=y", cfg)


if __name__ == "__main__":
    unittest.main()
