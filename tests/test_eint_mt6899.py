#!/usr/bin/env python3
"""Cross-check MT6899 EINT driver data against the DTS fragment.

Fail-closed: the C table, the binding and the vendor DTS matrix
must agree exactly, or the eventual port would misroute an
interrupt. Run from the repo root.
"""
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
HEADER = ROOT / "drivers/pinctrl/mediatek/mtk-eint-mt6899.h"
SOURCE = ROOT / "drivers/pinctrl/mediatek/mtk-eint-mt6899.c"
BINDING = (ROOT / "Documentation/devicetree/bindings/pinctrl"
           / "mediatek,mt6983-eint.yaml")
DTSI = ROOT / "arch/arm64/boot/dts/mediatek/mt6899-gpio-eint.dtsi"


def c_pins(text):
    return [tuple(map(int, m.groups())) for m in re.finditer(
        r"MT6899_EINT_PIN\((\d+), (\d+), (\d+), (\d+)\)", text)]


def dts_pins(text):
    matrix = re.search(r"mediatek,pins = (.*?);", text, re.S)
    assert matrix, "mediatek,pins not found in DTS fragment"
    return [tuple(map(int, t.split()))
            for t in re.findall(r"<([\d ]+)>", matrix.group(1))]


def check(pins):
    """Invariants mtk_eint_mt6899_validate() enforces in C."""
    assert len(pins) == 152, len(pins)
    ids = [p[0] for p in pins]
    assert len(set(ids)) == 152
    assert not [i for i in ids if 131 <= i <= 234], "gap id present"
    assert sorted(ids) == list(range(131)) + list(range(235, 256))
    coords = [(p[1], p[2]) for p in pins]
    assert len(set(coords)) == 152
    for inst, count in enumerate([12, 46, 40, 33, 21]):
        idx = sorted(p[2] for p in pins if p[1] == inst)
        assert idx == list(range(count)), (inst, idx)
    assert [p[0] for p in pins if p[3]] == list(range(35))
    assert all(p[3] in (0, 1) for p in pins)


class EintMt6899(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.header = HEADER.read_text()
        cls.source = SOURCE.read_text()
        cls.binding = BINDING.read_text()
        cls.dtsi = DTSI.read_text()

    def test_table_matches_dts_verbatim(self):
        self.assertEqual(c_pins(self.header), dts_pins(self.dtsi))

    def test_table_invariants(self):
        check(c_pins(self.header))

    def test_touch_pin_coordinate(self):
        # GPIO9 touch INT: instance 3, index 6, debounce.
        self.assertIn((9, 3, 6, 1), c_pins(self.header))

    def test_no_hardware_access(self):
        code = re.sub(r"/\*.*?\*/", "", self.source, flags=re.S)
        for token in ("readl", "writel", "ioremap", "request_irq",
                      "mtk_eint_do_init("):
            self.assertNotIn(token, code)

    def test_binding_contract(self):
        for token in ("mediatek,mt6983-eint", "reg-names",
                      "mediatek,instance-num",
                      "mediatek,total-pin-number", "mediatek,pins",
                      "unevaluatedProperties: false"):
            self.assertIn(token, self.binding)
        # Consumers reference pio, not eint: no irq-controller.
        self.assertNotIn("interrupt-controller:", self.binding)

    def test_dtsi_disabled_reg_names_no_unmask(self):
        # Integration rename: standard spelling, same 5 values/order.
        self.assertIn(
            'reg-names = "eint-e", "eint-s", "eint-w", '
            '"eint-n", "eint-c";', self.dtsi)
        self.assertNotRegex(self.dtsi, r"(?m)^\s*reg-name\s*=")
        # Both gpio and eint stay disabled; rename enables nothing.
        self.assertEqual(self.dtsi.count('status = "disabled";'), 2)
        self.assertNotIn('status = "okay"', self.dtsi)
        # No consumer described here: touch GPIO9 IRQ stays masked
        # (no interrupt-parent/interrupts consumer, no &eint ref).
        body = re.sub(r"/\*.*?\*/", "", self.dtsi, flags=re.S)
        self.assertNotIn("interrupt-parent", body)
        self.assertNotIn("&eint", body)
        # Fonte unica: rodin_defconfig. EINT validator built-in
        # (=y deliberado: sem ele o objeto nao compilava e o
        # validator nao tinha chamador; nos DTS disabled acima e
        # may_unmask -EPERM, nada desmascara). Pin exato: =m ou
        # ausencia tambem reprova (drift silencioso nao passa).
        cfg = (ROOT / "arch/arm64/configs"
               / "rodin_defconfig").read_text()
        self.assertIn("CONFIG_EINT_MTK_MT6899=y", cfg)
        self.assertNotIn("CONFIG_EINT_MTK_MT6899=m", cfg)

    def test_sparse_bitmap_rank_no_alias(self):
        # Bitmap literal in header must encode exactly present ids.
        m = re.search(r"mt6899_eint_id_bitmap\[.*?\{(.*?)\};",
                      self.header, re.S)
        self.assertIsNotNone(m)
        words = [int(x, 16) for x in
                 re.findall(r"0x([0-9a-fA-F]+)ULL", m.group(1))]
        self.assertEqual(len(words), 4)
        present = {i for i in range(256)
                   if words[i // 64] >> (i % 64) & 1}
        pins = c_pins(self.header)
        self.assertEqual(present, {p[0] for p in pins})
        self.assertEqual(len(present), 152)
        # Rank/slot bijection; gap ids get no slot (no alias to 0).
        slot = {pid: n for n, pid in enumerate(sorted(present))}
        self.assertEqual([slot[p[0]] for p in pins], list(range(152)))
        self.assertTrue(all(i not in slot for i in range(131, 235)))
        self.assertEqual((slot[0], slot[130], slot[235], slot[255]),
                         (0, 130, 131, 151))
        # Touch GPIO9: slot 9, coordinate unchanged, still gated.
        self.assertEqual(slot[9], 9)
        for token in ("mtk_eint_mt6899_id_to_slot",
                      "mtk_eint_mt6899_slot_to_id",
                      "mtk_eint_mt6899_may_unmask",
                      "MT6899_EINT_TOUCH_ID"):
            self.assertIn(token, self.header + self.source)
        code = re.sub(r"/\*.*?\*/", "", self.source, flags=re.S)
        self.assertIn("return -EPERM;", code)
        self.assertIn("return -ENODEV;", code)
        # Sorted table is what makes slot == table index true.
        ids = [p[0] for p in pins]
        self.assertEqual(ids, sorted(ids))

    def test_sparse_negatives(self):
        pins = c_pins(self.header)
        # Any gap id, swapped order or bitmap/table drift breaks it.
        for mutate in (
            lambda p: p[:131] + [(200, 4, 0, 0)] + p[131:],
            lambda p: [p[1], p[0]] + p[2:],
            lambda p: p[:-1] + [(255, 4, 20, 1)],
        ):
            with self.assertRaises(AssertionError):
                check(mutate(list(pins)))

    def test_negatives(self):
        pins = c_pins(self.header)
        for mutate in (
            lambda p: p[:-1],                       # dropped pin
            lambda p: p + [(131, 0, 12, 0)],        # gap id
            lambda p: [(0, 3, 0, 1)] + p[1:-1] + [p[0]],  # dup id
            lambda p: p[:40] + [(40, 3, 20, 1)] + p[41:],  # deb>34
            lambda p: p[:1] + [(1, 3, 0, 1)] + p[2:],  # dup coord
        ):
            with self.assertRaises(AssertionError):
                check(mutate(list(pins)))


if __name__ == "__main__":
    unittest.main()
