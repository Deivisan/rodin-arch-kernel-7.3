#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Negative tests for the MT6899 disp-dsc fail-closed checker.

NAO-FLASHABLE: every mutation that would enable the DSC block,
guess its parameters or let probe touch hardware must fail.
"""
import importlib.util
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location(
    "check_disp_dsc",
    ROOT / "scripts" / "check-rodin-disp-dsc-mt6899-failclosed.py")
checker = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(checker)


def load_texts():
    return {f: (ROOT / f).read_text(errors="ignore")
            for f in checker.FILES}


class DispDscFailClosed(unittest.TestCase):
    def setUp(self):
        self.texts = load_texts()

    def mutated(self, path, old, new):
        texts = dict(self.texts)
        self.assertIn(old, texts[path])
        texts[path] = texts[path].replace(old, new, 1)
        return texts

    def test_tree_passes(self):
        self.assertEqual(checker.validate(self.texts), [])

    def test_dts_flip_okay_fails(self):
        texts = self.mutated(
            checker.DTS,
            'clocks = <&dispsys1_config_clk 21>;\n\t\t\tstatus = "disabled";',
            'clocks = <&dispsys1_config_clk 21>;\n\t\t\tstatus = "okay";')
        self.assertTrue(checker.validate(texts))

    def test_dts_wrong_reg_fails(self):
        texts = self.mutated(checker.DTS, "0x14206000 0 0x1000",
                             "0x14207000 0 0x1000")
        self.assertTrue(checker.validate(texts))

    def test_measured_guess_fails(self):
        texts = self.mutated(checker.DRV, ".measured = false",
                             ".measured = true")
        self.assertTrue(checker.validate(texts))

    def test_clock_enable_fails(self):
        texts = self.mutated(checker.DRV, "return -ENODEV;\n}\n\nstatic const",
                             "clk_prepare_enable(clk);\n\treturn 0;\n}\n\nstatic const")
        self.assertTrue(checker.validate(texts))

    def test_defconfig_enable_fails(self):
        texts = self.mutated(
            checker.FRAG,
            "# CONFIG_DRM_MEDIATEK_DISP_DSC_MT6899 is not set",
            "CONFIG_DRM_MEDIATEK_DISP_DSC_MT6899=y")
        self.assertTrue(checker.validate(texts))

    def test_kconfig_default_y_fails(self):
        texts = self.mutated(checker.KCFG, "\tdepends on DRM_MEDIATEK && OF",
                             "\tdepends on DRM_MEDIATEK && OF\n\tdefault y")
        self.assertTrue(checker.validate(texts))

    def test_measured_true_behind_comment_fails(self):
        texts = self.mutated(checker.DRV, ".measured = false",
                             "/* .measured = false */ .measured = true")
        self.assertTrue(checker.validate(texts))

    def test_enodev_only_in_comment_fails(self):
        texts = dict(self.texts)
        texts[checker.DRV] = texts[checker.DRV].replace(
            "return -ENODEV;", "/* return -ENODEV; */ return 0;")
        self.assertTrue(checker.validate(texts))

    def test_writeq_fails(self):
        texts = self.mutated(checker.DRV, "return -ENODEV;\n}\n\nstatic const",
                             "writeq(1, regs);\n\treturn -ENODEV;\n}\n\nstatic const")
        self.assertTrue(checker.validate(texts))

    def test_threaded_irq_fails(self):
        texts = self.mutated(
            checker.DRV, "return -ENODEV;\n}\n\nstatic const",
            "devm_request_threaded_irq(dev, irq, NULL, NULL, 0, \"x\", NULL);"
            "\n\treturn -ENODEV;\n}\n\nstatic const")
        self.assertTrue(checker.validate(texts))

    def test_defer_swallowed_fails(self):
        texts = self.mutated(checker.DRV, "if (irq < 0)\n\t\treturn irq;",
                             "if (irq < 0)\n\t\treturn -EINVAL;")
        self.assertTrue(checker.validate(texts))

    def test_contract_arity_fails(self):
        texts = self.mutated(checker.DRV,
                             "contract_valid(reg_start, reg_size, irq,",
                             "contract_valid(reg_start, reg_size,")
        self.assertTrue(checker.validate(texts))

    def test_reg_alias_cast_fails(self):
        texts = self.mutated(checker.DRV,
                             "reg_start = res ? res->start : 0;",
                             "reg_start = res ? (u32)res->start : 0;")
        self.assertTrue(checker.validate(texts))

    def test_params_product_reverso_fails(self):
        texts = self.mutated(
            checker.HDR,
            "p->slice_count != MT6899_DISP_DSC_PANEL_WIDTH / p->slice_width",
            "p->slice_count * p->slice_width != MT6899_DISP_DSC_PANEL_WIDTH")
        self.assertTrue(checker.validate(texts))


if __name__ == "__main__":
    unittest.main()
