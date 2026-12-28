#!/usr/bin/env python3
"""Fail-closed contract for patch 0126 (mt6991 PCIe host data).

Cross-checks the patch against the DTS lane facts: compatible
mediatek,mt6991-pcie, vendor reset-names "mac"/"phy", SYS_CLK_RDY
10us from vendor pre_init, power_up refusing with -EOPNOTSUPP and
zero register writes in the added code.  Also pins the host DTS
itself (ranges windows, pci-domain, max-link-speed, phy pairing,
all five nodes disabled, no &pcie* override in the board/SoC DTS):
before this, the test never read the DTS, so an overlapping
ranges window, a duplicated domain or a status="okay" flip (any
spacing, or via &pcie0 in mt6899-rodin.dts) passed unchecked.
NAO-FLASHABLE, HW=0: no flip is authorised by this test passing.
"""
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
PATCH = ROOT / "patches/rodin/0126-pci-mediatek-gen3-mt6991-host-data.patch"
CONFIG = ROOT / "arch/arm64/configs/rodin-73-pcie-host.config"
DTS = ROOT / "arch/arm64/boot/dts/mediatek"
# Vendor host windows (mt6991.dts via mt6899-pcie.dtsi header):
# pcie0 0x50000000+128MiB, pcie1 0x58000000+384MiB, contiguous.
WINDOWS = ((0x50000000, 0x08000000), (0x58000000, 0x18000000))
LANES = (1, 2)  # pciephy0/1 num-lanes; max-link-speed=<3> pcie0 only


def _cells(block, prop):
    m = re.search(r"\b%s\s*=\s*<([^>]*)>;" % re.escape(prop), block, re.S)
    return [int(c, 0) for c in m.group(1).split()] if m else None


def dts_errors(pcie, board):
    """Host-DTS contract errors; board = rodin.dts + mt6899.dtsi text."""
    errs = []
    pcie = re.sub(r"/\*.*?\*/", "", pcie, flags=re.S)
    board = re.sub(r"/\*.*?\*/", "", board, flags=re.S)
    status = re.findall(r'\bstatus\s*=\s*"([^"]*)";', pcie)
    if status != ["disabled"] * 5:
        errs.append("status no fragmento pcie: %r, quer 5x disabled" % status)
    if re.search(r"&pcie\d?\b|&pciephy\d\b", board):
        errs.append("&pcie*/&pciephy* override fora do fragmento (flip?)")
    windows = []
    for idx in (0, 1):
        m = re.search(r"\bpcie%d:\s*pcie@\w+\s*\{(.*?)\n\};" % idx,
                      pcie, re.S)
        phy = re.search(r"\bpciephy%d:\s*phy@\w+\s*\{(.*?)\n\};" % idx,
                        pcie, re.S)
        if not m or not phy:
            errs.append("pcie%d/pciephy%d ausente" % (idx, idx))
            continue
        blk, pblk = m.group(1), phy.group(1)
        # Fallback mt8196-pcie: items exigido pelo binding upstream
        # pci/mediatek-pcie-gen3.yaml (gate G1), host segue disabled.
        if blk.count('compatible = "mediatek,mt6991-pcie", '
                     '"mediatek,mt8196-pcie";') != 1:
            errs.append("pcie%d compatible != mt6991+mt8196-pcie" % idx)
        if _cells(blk, "linux,pci-domain") != [idx]:
            errs.append("pcie%d linux,pci-domain != <%d>" % (idx, idx))
        if _cells(blk, "bus-range") != [0, 0xFF]:
            errs.append("pcie%d bus-range != <0 0xff>" % idx)
        if _cells(blk, "max-link-speed") != ([3] if idx == 0 else None):
            errs.append("pcie%d max-link-speed fora do vendor" % idx)
        if not re.search(r"\bphys\s*=\s*<&pciephy%d>;" % idx, blk):
            errs.append("pcie%d phys != <&pciephy%d>" % (idx, idx))
        if _cells(pblk, "num-lanes") != [LANES[idx]]:
            errs.append("pciephy%d num-lanes != <%d>" % (idx, LANES[idx]))
        rng = _cells(blk, "ranges")
        # 3 pci cells + 2 cpu cells + 2 size cells, identity window.
        if not rng or len(rng) != 7 or rng[0] != 0x82000000 \
                or rng[1] or rng[3] or rng[2] != rng[4] or rng[5]:
            errs.append("pcie%d ranges malformado: %r" % (idx, rng))
        else:
            windows.append((rng[4], rng[6]))
    if windows != list(WINDOWS):
        errs.append("janelas ranges %r != vendor %r" % (windows, WINDOWS))
    for (a, sa), (b, sb) in zip(windows, windows[1:]):
        if a + sa > b:
            errs.append("janelas ranges sobrepostas: "
                        "%#x+%#x > %#x" % (a, sa, b))
    return errs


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

    def _dts(self):
        pcie = (DTS / "mt6899-pcie.dtsi").read_text()
        board = (DTS / "mt6899-rodin.dts").read_text() + \
            (DTS / "mt6899.dtsi").read_text()
        return pcie, board

    def test_host_dts_contract(self):
        pcie, board = self._dts()
        self.assertEqual(dts_errors(pcie, board), [])

    def test_host_dts_mutacoes_reprovam(self):
        pcie, board = self._dts()
        self.assertEqual(dts_errors(pcie, board), [])
        bad = [
            # flip com espacamento fora da string exata antiga
            pcie.replace('status = "disabled";', 'status="okay";', 1),
            # janela pcie0 invade a do pcie1 (overlap)
            pcie.replace("0 0x8000000", "0 0x10000000", 1),
            # dominio duplicado
            pcie.replace("linux,pci-domain = <1>;",
                         "linux,pci-domain = <0>;", 1),
            # lanes/speed incoerentes com o vendor
            pcie.replace("num-lanes = <1>;", "num-lanes = <4>;", 1),
            pcie.replace("max-link-speed = <3>;",
                         "max-link-speed = <4>;", 1),
            # host apontando para a phy errada
            pcie.replace("phys = <&pciephy0>;", "phys = <&pciephy1>;", 1),
        ]
        for mut in bad:
            self.assertNotEqual(mut, pcie)
            self.assertTrue(dts_errors(mut, board), mut[:80])
        # flip via override no board DTS, fragmento intacto
        self.assertTrue(dts_errors(
            pcie, board + '\n&pcie0 { status = "okay"; };\n'))

    def test_config_module_only(self):
        cfg = CONFIG.read_text()
        self.assertIn("CONFIG_PCIE_MEDIATEK_GEN3=m", cfg)
        self.assertNotIn("CONFIG_PCIE_MEDIATEK_GEN3=y", cfg)


if __name__ == "__main__":
    unittest.main()
