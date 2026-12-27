#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Tests for check_display_touch_disabled.py (fail-closed, no push).

Positive: the real consolidated DTS passes; prohibition comments
mentioning DL0/enroll/raw/okay do not trip the checker.
Negative: every mutation is applied to a throwaway copy of the DTS
tree in a temp dir and must be rejected (rc != 0 with FAIL).
Run: python3 -m unittest -v test_check_display_touch_disabled
"""
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
CHECKER = HERE.parent / "scripts" / "check_display_touch_disabled.py"
SRC = HERE.parent
MEDIATEK = SRC / "arch" / "arm64" / "boot" / "dts" / "mediatek"
PINFUNC = SRC / "include" / "dt-bindings" / "pinctrl" / "mt6899-pinfunc.h"


def run_checker(dts=None):
    cmd = [sys.executable, str(CHECKER)] + ([str(dts)] if dts else [])
    return subprocess.run(cmd, capture_output=True, text=True, timeout=60)


class CheckerTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="orch3-08-checker-"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        dst = self.tmp / "arch" / "arm64" / "boot" / "dts" / "mediatek"
        dst.mkdir(parents=True)
        for f in MEDIATEK.iterdir():
            if f.suffix in (".dts", ".dtsi"):
                shutil.copy2(f, dst / f.name)
        hdr = self.tmp / "include" / "dt-bindings" / "pinctrl"
        hdr.mkdir(parents=True)
        shutil.copy2(PINFUNC, hdr / PINFUNC.name)
        self.rodin = dst / "mt6899-rodin.dts"

    def mutate_rodin(self, transform):
        text = self.rodin.read_text()
        new = transform(text)
        self.assertNotEqual(new, text, "mutation did not change the DTS")
        self.rodin.write_text(new)

    def assert_rejected(self, why):
        r = run_checker(self.rodin)
        self.assertNotEqual(r.returncode, 0, f"{why}: checker passed\n{r.stdout}")
        self.assertIn("FAIL", r.stdout, f"{why}: no FAIL line\n{r.stdout}")

    # ---- positive -------------------------------------------------
    def test_real_consolidated_dts_passes(self):
        r = run_checker()  # default input = orch3-display-touch tree
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("PASS", r.stdout)
        self.assertIn("sole status=\"okay\"", r.stdout)

    def test_copy_passes_and_comments_do_not_trip(self):
        self.mutate_rodin(lambda t: t + '\n/* no DL0, no enroll, no raw, '
                                        'never status = "okay" here */\n')
        r = run_checker(self.rodin)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    # ---- negative: flip to okay -----------------------------------
    def test_flip_display_dsi0_okay_rejected(self):
        self.mutate_rodin(lambda t: t + '\n&dsi0 { status = "okay"; };\n')
        self.assert_rejected("dsi0 flip")

    def test_flip_panel_okay_rejected(self):
        self.mutate_rodin(lambda t: t + '\n&rodin_42_02_0a_dsc_vdo '
                                        '{ status = "okay"; };\n')
        self.assert_rejected("panel1 flip")

    def test_flip_mipi_okay_rejected(self):
        self.mutate_rodin(lambda t: t + '\n&mipi_tx_config1 '
                                        '{ status = "okay"; };\n')
        self.assert_rejected("mipi flip")

    def test_flip_touch_okay_rejected(self):
        self.mutate_rodin(lambda t: t + '\n&goodix_touch '
                                        '{ status = "okay"; };\n')
        self.assert_rejected("touch flip")

    def test_flip_dispsys_clk_okay_rejected(self):
        self.mutate_rodin(lambda t: t + '\n&dispsys_config_clk '
                                        '{ status = "okay"; };\n')
        self.assert_rejected("dispsys clock provider flip")

    def test_flip_disp_dsc_smi_iommu_okay_rejected(self):
        # DSC wrap/SMI/IOMMU de display: REQUIRED no checker
        # (noite-0642 lane09); flip nao pode passar.
        for label in ("disp_dsc_wrap0", "smi_disp_common",
                      "disp_iommu"):
            with self.subTest(label=label):
                self.setUp()
                self.mutate_rodin(
                    lambda t, label=label: t + f'\n&{label} '
                    '{ status = "okay"; };\n')
                self.assert_rejected(f"{label} flip")

    def test_missing_disp_dsc_wrap_rejected(self):
        # Sem REQUIRED, apagar o no passava (provado no HEAD
        # 71ab07c): existencia tambem e fail-closed.
        def drop(text):
            return re.sub(
                r"\n\t\tdisp_dsc_wrap0: disp1-dsc-wrap0@14206000 "
                r"\{.*?\n\t\t\};\n", "\n", text, count=1, flags=re.S)
        self.mutate_rodin(drop)
        self.assert_rejected("disp_dsc_wrap0 missing")

    def test_implicit_okay_disp_mutex_rejected(self):
        # No status = implicit "okay" in DT: a new display-pipeline
        # device must not escape the sole-okay accounting.
        self.mutate_rodin(lambda t: t + '\n/ { soc { disp_mutex_mut: '
                                        'mutex@14900000 { compatible = '
                                        '"mediatek,mt6899-mutex"; reg = '
                                        '<0 0x14900000 0 0x1000>; }; }; };\n')
        self.assert_rejected("implicit okay disp mutex")

    def test_implicit_okay_panel_rejected(self):
        self.mutate_rodin(lambda t: t + '\n/ { soc { panel_mut: '
                                        'panel@2 { compatible = '
                                        '"o10_mut,lcm"; reg = <2>; }; '
                                        '}; };\n')
        self.assert_rejected("implicit okay panel")

    def test_stripped_dispsys_status_rejected(self):
        # Required-list proof (flip alone is already caught by the
        # sole-okay rule): removing status from BOTH the definition
        # in mt6899-clocks.dtsi and the rodin override makes the
        # clock provider implicit-okay and must fail closed.
        clocks = self.rodin.parent / "mt6899-clocks.dtsi"
        text = clocks.read_text()
        i = text.index("dispsys_config_clk: syscon@14000000 {")
        j = text.index('\t\t\tstatus = "disabled";\n', i)
        clocks.write_text(text[:j] + text[j + len(
            '\t\t\tstatus = "disabled";\n'):])
        self.mutate_rodin(lambda t: t.replace(
            '&dispsys_config_clk {\n\tstatus = "disabled";\n};\n',
            '&dispsys_config_clk {\n};\n', 1))
        self.assert_rejected("dispsys status stripped")

    def test_implicit_okay_ovl_dsc_rejected(self):
        for label, name, compat in (
                ("ovl_mut", "ovl@14001000", "mediatek,mt6899-ovl"),
                ("dsc_mut", "dsc@14002000", "mediatek,mt6899-dsc")):
            with self.subTest(compat=compat):
                self.setUp()
                self.mutate_rodin(
                    lambda t, label=label, name=name, compat=compat:
                    t + f'\n/ {{ soc {{ {label}: {name} {{ compatible = '
                        f'"{compat}"; reg = <0 0x14001000 0 0x1000>; '
                        f'}}; }}; }};\n')
                self.assert_rejected(f"implicit okay {compat}")

    def test_implicit_okay_backlight_framebuffer_rejected(self):
        # Sem no/binding de backlight medido no rodin e FB off:
        # backlight/framebuffer/lcd/brightness sem status e okay
        # implicito e nao pode escapar da regra 3 (lane09 0312).
        for name, compat in (
                ("backlight", "pwm-backlight"),
                ("backlight", "gpio-backlight"),
                ("framebuffer@0", "simple-framebuffer"),
                ("lcd@0", "vendor,lcd-x"),
                ("brightness", "vendor,brightness-ctrl")):
            with self.subTest(compat=compat):
                self.setUp()
                self.mutate_rodin(
                    lambda t, name=name, compat=compat:
                    t + f'\n/ {{ {name} {{ compatible = "{compat}"; '
                        f'}}; }};\n')
                self.assert_rejected(f"implicit okay {compat}")

    def test_implicit_okay_drm_touch_ic_rejected(self):
        # DRM core/bridge/connector e touch IC de vendor fora da
        # lista antiga (chipone/raydium/sitronix/hid-over-i2c) sem
        # status = okay implicito: escapavam da regra 3 e da
        # contagem sole-okay (provado na base 2cc9dd8, lane08 0442).
        # Nenhum no real da arvore casa os termos novos.
        for name, compat in (
                ("drm@14000000", "mediatek,mt6899-drm"),
                ("bridge@0", "mediatek,mt6899-drm-bridge"),
                ("connector@0", "hdmi-connector"),
                ("crtc@0", "mediatek,mt6899-crtc"),
                ("lvds@0", "mediatek,mt6899-lvds"),
                ("screen@0", "vendor,screen-x"),
                ("oled@0", "vendor,oled-x"),
                ("ts@0", "chipone,icn8318"),
                ("ts@0", "raydium,rm692e5"),
                ("ts@0", "sitronix,st7123"),
                ("ts@0", "hid-over-i2c"),
                ("digitizer@0", "wacom,w9013")):
            with self.subTest(compat=compat):
                self.setUp()
                self.mutate_rodin(
                    lambda t, name=name, compat=compat:
                    t + f'\n/ {{ soc {{ {name} {{ compatible = '
                        f'"{compat}"; }}; }}; }};\n')
                self.assert_rejected(f"implicit okay {compat}")

    def test_disabled_drm_node_passes(self):
        # Controle positivo: termo novo nao e proibicao absoluta;
        # descricao disabled continua permitida (sem flip).
        self.mutate_rodin(
            lambda t: t + '\n/ { soc { drm@14000000 { compatible = '
                          '"mediatek,mt6899-drm"; status = '
                          '"disabled"; }; }; };\n')
        r = run_checker(self.rodin)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_second_okay_uart1_rejected(self):
        self.mutate_rodin(lambda t: t + '\n&uart1 { status = "okay"; };\n')
        self.assert_rejected("second okay")

    def test_uart0_okay_removed_rejected(self):
        self.mutate_rodin(lambda t: t.replace(
            '&uart0 {\n\tstatus = "okay";\n};',
            '&uart0 {\n\tstatus = "disabled";\n};', 1))
        self.assert_rejected("zero okay")

    def test_status_ok_alias_rejected(self):
        self.mutate_rodin(lambda t: t + '\n&rodin_36_02_0b_dsc_vdo '
                                        '{ status = "ok"; };\n')
        self.assert_rejected('status "ok" alias')

    def test_implicit_okay_framebuffer_rejected(self):
        # simple-framebuffer sem status = okay implicito: scanout
        # sem provider provado nao pode escapar do sole-okay.
        self.mutate_rodin(lambda t: t + '\n/ { framebuffer@0 { '
                                        'compatible = '
                                        '"simple-framebuffer"; reg = '
                                        '<0 0x80000000 0 0x100000>; '
                                        '}; };\n')
        self.assert_rejected("implicit okay framebuffer")

    def test_framebuffer_disabled_still_rejected(self):
        # LK framebuffer (atag,videolfb) nao e descrito na DTS e
        # nao tem reg vendor: proibido mesmo disabled.
        self.mutate_rodin(lambda t: t + '\n/ { videolfb { '
                                        'compatible = "atag,videolfb"; '
                                        'status = "disabled"; }; };\n')
        self.assert_rejected("videolfb inventado")

    def test_implicit_okay_backlight_rejected(self):
        self.mutate_rodin(lambda t: t + '\n/ { soc { backlight { '
                                        'compatible = "pwm-backlight"; '
                                        '}; }; };\n')
        self.assert_rejected("implicit okay backlight")

    # ---- negative: forbidden tokens -------------------------------
    def test_dl0_token_rejected(self):
        self.mutate_rodin(lambda t: t + '\n/ { dl0 = <1>; };\n')
        self.assert_rejected("DL0 token")

    def test_enroll_token_rejected(self):
        self.mutate_rodin(lambda t: t + '\n/ { enroll = <1>; };\n')
        self.assert_rejected("enroll token")

    def test_raw_token_rejected(self):
        self.mutate_rodin(lambda t: t + '\n/ { raw-data = <1>; };\n')
        self.assert_rejected("raw token")

    # ---- negative: missing / unprovable ---------------------------
    def test_missing_mipi_include_rejected(self):
        self.mutate_rodin(lambda t: t.replace(
            '#include "mt6899-mipi-dphy.dtsi"\n', "", 1))
        self.assert_rejected("mipi nodes missing")

    def test_panel_without_status_rejected(self):
        # Strip BOTH the definition status and the board-final
        # &rodin_42_02_0a_dsc_vdo override (noite-0712 lane10):
        # either one alone still proves the panel disabled.
        def drop(text):
            text = re.sub(r"(panel1@0 \{.*?)\n\t\t\t\tstatus = \"disabled\";",
                          r"\1", text, count=1, flags=re.S)
            return text.replace(
                '&rodin_42_02_0a_dsc_vdo {\n\tstatus = "disabled";\n};\n',
                '&rodin_42_02_0a_dsc_vdo {\n};\n', 1)
        self.mutate_rodin(drop)
        self.assert_rejected("panel1 without status")

    def test_fragment_last_word_rejected(self):
        # Board-final-word gate: dropping the final &mipi_tx_config0
        # re-disable leaves mt6899-mipi-dphy.dtsi with the last
        # assignment; a fragment flip would then arm the DTB even
        # without this checker.  Must fail closed.
        self.mutate_rodin(lambda t: t.replace(
            '&mipi_tx_config0 {\n\tstatus = "disabled";\n};\n', '', 1))
        self.assert_rejected("mipi fragment has last word")

    def test_fragment_flip_after_board_rejected(self):
        # Simulated flip in a late fragment (focaltech is included
        # after the first &goodix_touch override): the board-final
        # re-disable keeps the DTB disabled and the checker must
        # still reject the okay assignment itself.
        frag = self.rodin.parent / "mt6899-touch-focaltech.dtsi"
        frag.write_text(frag.read_text().replace(
            'status = "disabled";', 'status = "okay";', 1))
        self.assert_rejected("focaltech fragment flip")

    def test_delete_node_rejected(self):
        self.mutate_rodin(lambda t: t + "\n/delete-node/ &dsi0;\n")
        self.assert_rejected("/delete-node/")

    def test_nonexistent_input_rejected(self):
        r = run_checker(self.tmp / "nope.dts")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("FAIL", r.stdout)

    @unittest.skipUnless(shutil.which("fdtdump") is None,
                         "fdtdump present: .dtb path is provable")
    def test_dtb_without_fdtdump_fails_closed(self):
        dtb = self.tmp / "mt6899-rodin.dtb"
        dtb.write_bytes(b"\xd0\x0d\xfe\xed" + b"\0" * 64)
        r = run_checker(dtb)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("FAIL", r.stdout)


if __name__ == "__main__":
    unittest.main(verbosity=2)
