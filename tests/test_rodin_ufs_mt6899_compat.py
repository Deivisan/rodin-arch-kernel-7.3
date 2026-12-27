#!/usr/bin/env python3
# Mutant tests: UFS MT6899 skeleton compatible claim.
# NAO-FLASHABLE, HW=0, zero escrita UFS. The skeleton claimed
# "mediatek,mt6899-ufs" while the ufshci DTS node, the binding,
# patch 0015 and the Kconfig help all say
# "mediatek,mt6899-ufshci": the audit claim was void and only
# the real ufs-mediatek driver could ever bind the node.
# Every mutant below must make the checker fail.
import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location(
    "ufs_checker_compat",
    ROOT / "scripts/check-rodin-ufs-mt6899-driver.py")
checker = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(checker)


def load_texts():
    return {rel: (ROOT / rel).read_text() for rel in checker.FILES}


class UfsMt6899CompatTest(unittest.TestCase):
    def setUp(self):
        self.texts = load_texts()

    def mutant(self, rel, old, new):
        texts = dict(self.texts)
        self.assertIn(old, texts[rel], f"mutant anchor gone: {old!r}")
        texts[rel] = texts[rel].replace(old, new, 1)
        self.assertTrue(checker.check_texts(texts),
                        f"mutant survived: {rel} {old!r} -> {new!r}")

    def test_real_tree_passes(self):
        self.assertEqual(checker.check_texts(self.texts), [])

    def test_lookalike_compatible_fails(self):
        # The original bug: claim a string no node carries.
        self.mutant(checker.DRV,
                    '"mediatek,mt6899-ufshci"',
                    '"mediatek,mt6899-ufs"')

    def test_fallback_compatible_fails(self):
        # A second, generic fallback would widen the claim.
        self.mutant(checker.DRV,
                    '{ .compatible = "mediatek,mt6899-ufshci" },',
                    '{ .compatible = "mediatek,mt6899-ufshci" },\n'
                    '\t{ .compatible = "mediatek,mt8183-ufshci" },')

    def test_dts_compatible_drift_fails(self):
        self.mutant(checker.DTS,
                    'compatible = "mediatek,mt6899-ufshci";',
                    'compatible = "mediatek,mt6899-ufs";')

    def test_kconfig_claim_drift_fails(self):
        self.mutant(checker.KCFG,
                    "mediatek,mt6899-ufshci",
                    "mediatek,mt6899-ufs")


if __name__ == "__main__":
    unittest.main()
