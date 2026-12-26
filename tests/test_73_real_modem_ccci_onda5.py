#!/usr/bin/env python3
"""Onda5 modem-CCCI skeleton: checker + mutation proof.

Runs against the real tree (parent of tests/) and mutates
copies of the real texts in memory: every flip that would
enable boot/IPC/firmware/consumer wiring must FAIL the
checker.  No skip mechanism: missing files are failures.
NAO-FLASHABLE, HW=0.
"""
import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location(
    "check_ccci_skeleton",
    ROOT / "scripts" / "check-rodin-modem-ccci-skeleton.py")
checker = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(checker)


def real_texts():
    return {k: (ROOT / rel).read_text()
            for k, rel in checker.PATHS.items()}


class TestCcciSkeleton(unittest.TestCase):
    def audit(self, mutate=None):
        texts = real_texts()
        if mutate:
            key, old, new = mutate
            self.assertIn(old, texts[key], f"mutacao sem alvo: {old!r}")
            texts[key] = texts[key].replace(old, new, 1)
        return checker.audit_texts(texts)

    def test_base_passes_and_reports_overlap(self):
        err, ovl = self.audit()
        self.assertEqual(err, [])
        # dpmaif alloc-ranges cover mkp + pmsg + each other.
        self.assertGreaterEqual(len(ovl), 3)

    def test_flip_ccif_okay_fails(self):
        err, _ = self.audit(("modem",
                             'mediatek,sram-size = <512>;\n\tstatus = "disabled";',
                             'mediatek,sram-size = <512>;\n\tstatus = "okay";'))
        self.assertTrue(err)

    def test_duplicate_status_last_wins_fails(self):
        err, _ = self.audit(("modem", '\tstatus = "disabled";\n};\n\ndpmaif:',
                             '\tstatus = "disabled";\n\tstatus = "okay";\n};\n\ndpmaif:'))
        self.assertTrue(err)

    def test_enable_dpmaif_pool_fails_overlap(self):
        # Enabling one pool makes its overlaps intolerable.
        err, _ = self.audit(("rodin",
                             'alloc-ranges = <0x0 0x40000000 0x0 0xf0000000>;\n\t\t\tstatus = "disabled";',
                             'alloc-ranges = <0x0 0x40000000 0x0 0xf0000000>;\n\t\t\tstatus = "okay";'))
        self.assertTrue(any("overlap" in e or "status" in e
                            for e in err))

    def test_memory_region_consumer_fails(self):
        err, _ = self.audit(("modem", '\tstatus = "disabled";\n};\n\nccifdriver:',
                             '\tmemory-region = <&dpmaif_resv_cache_mem>;\n\tstatus = "disabled";\n};\n\nccifdriver:'))
        self.assertTrue(err)

    def test_pool_fixed_reg_fails(self):
        err, _ = self.audit(("rodin", "ccci-dpmaif-cache-memory {",
                             "ccci-dpmaif-cache-memory {\n\t\t\treg = <0x0 0x80000000 0x0 0x190000>;"))
        self.assertTrue(err)

    def test_probe_return_zero_fails(self):
        err, _ = self.audit(("driver", "return -ENODEV;", "return 0;"))
        self.assertTrue(err)

    def test_firmware_token_fails(self):
        err, _ = self.audit(("driver", "return -ENODEV;",
                             "request_firmware(NULL, NULL, NULL);\n\treturn -ENODEV;"))
        self.assertTrue(err)

    def test_ioremap_token_fails(self):
        err, _ = self.audit(("driver", "return -ENODEV;",
                             "ioremap(0x10209000, 0x1000);\n\treturn -ENODEV;"))
        self.assertTrue(err)

    def test_config_y_fails(self):
        err, _ = self.audit(("fragment",
                             "# CONFIG_MTK_CCCI_MT6899 is not set",
                             "CONFIG_MTK_CCCI_MT6899=y"))
        self.assertTrue(err)

    def test_kconfig_default_y_fails(self):
        err, _ = self.audit(("kconfig", "\tdepends on OF\n",
                             "\tdepends on OF\n\tdefault y\n"))
        self.assertTrue(err)

    def test_reg_overlap_mutation_fails(self):
        # Move ccif-md window onto ccif-ap.
        err, _ = self.audit(("modem", "<0 0x1020a000 0 0x1000>",
                             "<0 0x10209000 0 0x1000>"))
        self.assertTrue(err)


if __name__ == "__main__":
    unittest.main()
