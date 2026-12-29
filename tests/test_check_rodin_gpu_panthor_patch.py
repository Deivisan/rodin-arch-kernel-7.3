"""Cadeia patch Panthor MT6899 rodin 7.3 (NAO-FLASHABLE, HW=0).

Nenhum checker GPU lia patches/rodin/*.patch: trocar o .data da
entrada mediatek,mt6899-mali no 0003 por NULL (com SHA256SUMS
regenerado) passava rc=0 em todos os gates GPU/serie. Este teste
pina a cadeia DTS<->0003/0022/0024 com mutantes que tem que
reprovar no checker. Nao credita celula GPU.
"""
import importlib.util
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location(
    "gpu_panthor_patch",
    ROOT / "scripts/check-rodin-gpu-panthor-patch.py")
checker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checker)


class TestGpuPanthorPatch(unittest.TestCase):
    def setUp(self):
        self.texts, self.touching = checker.load(ROOT)

    def test_base_passa(self):
        self.assertEqual(checker.check(self.texts, self.touching), [])

    def test_self_test_mutantes(self):
        for name, passed in checker.self_test(self.texts,
                                              self.touching):
            self.assertTrue(passed, name)

    def test_mutante_data_null_reprova(self):
        texts = dict(self.texts)
        texts["p0003"] = texts["p0003"].replace(
            "+" + checker.ENTRY,
            "+" + checker.ENTRY.replace(
                "&soc_data_mediatek_mt8196", "NULL"), 1)
        self.assertNotEqual(texts["p0003"], self.texts["p0003"])
        self.assertTrue(checker.check(texts, self.touching))


if __name__ == "__main__":
    unittest.main()
