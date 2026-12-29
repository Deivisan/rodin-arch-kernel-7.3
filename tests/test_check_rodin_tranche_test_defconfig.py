#!/usr/bin/env python3
"""Testes lane 413 tranche TEST/EPF (memoria, sem IO de repo)."""
import importlib.util
import pathlib
import unittest

P = (pathlib.Path(__file__).resolve().parent.parent / "scripts" /
     "check-rodin-tranche-test-defconfig.py")
spec = importlib.util.spec_from_file_location("chk413", P)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


def good():
    off = "".join(f"# CONFIG_{s} is not set\n"
                  for s in mod.REQUIRED_OFF)
    keep = "".join(f"CONFIG_{s}={v}\n" for s, v in mod.KEEP.items())
    return {mod.DEFCONFIG: off + keep, mod.SEED: off + keep,
            mod.FRAGMENT: "# NAO-FLASHABLE\n" + off}


class TrancheTest(unittest.TestCase):
    def test_good(self):
        self.assertEqual(mod.check_texts(good()), [])

    def test_counts_order(self):  # folha antes do pai, sem orfao
        self.assertEqual(len(mod.REQUIRED_OFF), 20)
        o = mod.ORDER
        self.assertLess(o.index("PCI_EPF_TEST"),
                        o.index("PCI_ENDPOINT_CONFIGFS"))
        self.assertLess(o.index("PCI_ENDPOINT_CONFIGFS"),
                        o.index("PCI_ENDPOINT"))
        self.assertLess(o.index("PCI_ENDPOINT_TEST"),
                        o.index("PCI_ENDPOINT"))
        for leaf in mod.LEAVES:
            if "KUNIT" in leaf:
                self.assertLess(o.index(leaf), o.index("KUNIT"))
        self.assertLess(o.index("REGMAP_KUNIT"), o.index("KUNIT"))
        self.assertLess(o.index("KUNIT_TEST"), o.index("KUNIT"))

    def mut(self, name, old, new):
        f = good()
        f[name] = f[name].replace(old, new, 1)
        self.assertNotEqual(f[name], good()[name])
        self.assertTrue(mod.check_texts(f), (name, old))

    def test_religa_folha(self):
        self.mut(mod.DEFCONFIG, "# CONFIG_PCI_EPF_TEST is not set",
                 "CONFIG_PCI_EPF_TEST=m")

    def test_religa_kunit(self):
        self.mut(mod.SEED, "# CONFIG_KUNIT is not set",
                 "CONFIG_KUNIT=m")

    def test_religa_pai_epf(self):
        self.mut(mod.DEFCONFIG,
                 "# CONFIG_PCI_ENDPOINT_CONFIGFS is not set",
                 "CONFIG_PCI_ENDPOINT_CONFIGFS=y")

    def test_religa_endpoint(self):
        self.mut(mod.SEED, "# CONFIG_PCI_ENDPOINT is not set",
                 "CONFIG_PCI_ENDPOINT=y")

    def test_uapi_y(self):
        self.mut(mod.DEFCONFIG, "# CONFIG_UAPI_HEADER_TEST is not set",
                 "CONFIG_UAPI_HEADER_TEST=y")

    def test_apaga(self):
        self.mut(mod.DEFCONFIG, "# CONFIG_TIME_KUNIT_TEST is not set\n",
                 "")

    def test_duplica(self):
        self.mut(mod.SEED, "# CONFIG_KUNIT is not set",
                 "# CONFIG_KUNIT is not set\n# CONFIG_KUNIT is not set")

    def test_extra_frag(self):
        f = good()
        f[mod.FRAGMENT] += "# CONFIG_PCI is not set\n"
        self.assertTrue(mod.check_texts(f))

    def test_outro_frag_tripwire(self):
        f = good()
        f["rodin-73-pcie.config"] = "CONFIG_CLK_KUNIT_TEST=m\n"
        self.assertTrue(mod.check_texts(f))

    def test_pai_produto_off(self):
        self.mut(mod.DEFCONFIG, "CONFIG_EXT4_FS=y",
                 "# CONFIG_EXT4_FS is not set")

    def test_malformado(self):
        f = good()
        f[mod.DEFCONFIG] += "CONFIG_KUNIT =m\n"
        self.assertTrue(mod.check_texts(f))

    def test_arvore_real(self):  # lane6: sintetico nao basta
        root = pathlib.Path(__file__).resolve().parent.parent
        self.assertEqual(mod.check(root), [])

    def test_sem_fragmento(self):
        f = good()
        del f[mod.FRAGMENT]
        self.assertTrue(mod.check_texts(f))


if __name__ == "__main__":
    unittest.main()
