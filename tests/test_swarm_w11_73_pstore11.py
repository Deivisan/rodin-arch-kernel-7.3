import copy
import os
import sys
import unittest

sys.path.insert(0, os.path.join(
    os.path.dirname(__file__), "..", "lab", "swarm", "w11-73-pstore11"))

from pstore11_design import canonical_design, validate_design  # noqa: E402
from pstore11_guard import (  # noqa: E402
    assert_design_only, attempt_panic_trigger, attempt_region_assign,
    attempt_write,
)
from pstore11_layout import check_hypothetical_layout  # noqa: E402


class TestPstore11(unittest.TestCase):
    def mutated(self, **kw):
        d = copy.deepcopy(canonical_design())
        d.update(kw)
        return d

    # --- positive ---
    def test_canonical_ok(self):
        self.assertTrue(validate_design(canonical_design()))

    def test_guard_assert_ok(self):
        self.assertTrue(assert_design_only())

    def test_region_null(self):
        d = canonical_design()
        self.assertIsNone(d["region"])
        self.assertIsNone(d["region_base"])
        self.assertIsNone(d["region_size"])

    def test_nao_flashable_hw0_no_authorize(self):
        d = canonical_design()
        self.assertEqual(d["status"], "NAO-FLASHABLE")
        self.assertEqual(d["hw"], 0)
        self.assertIs(d["authorizes"], False)

    def test_dt_disabled_also_ok(self):
        self.assertTrue(validate_design(self.mutated(dt_node_status="disabled")))

    def test_hypothetical_layout_ok(self):
        self.assertTrue(check_hypothetical_layout(
            0x100000, {"record": 0x80000, "console": 0x40000}))

    # --- negative: fail-closed (>=12) ---
    def test_neg_status(self):
        with self.assertRaises(ValueError):
            validate_design(self.mutated(status="FLASHABLE"))

    def test_neg_hw(self):
        with self.assertRaises(ValueError):
            validate_design(self.mutated(hw=1))

    def test_neg_hw_bool(self):
        with self.assertRaises(ValueError):
            validate_design(self.mutated(hw=False))

    def test_neg_authorizes(self):
        with self.assertRaises(ValueError):
            validate_design(self.mutated(authorizes=bool(1)))

    def test_neg_backend_active(self):
        with self.assertRaises(ValueError):
            validate_design(self.mutated(backend="ramoops"))

    def test_neg_region_named(self):
        with self.assertRaises(ValueError):
            validate_design(self.mutated(region="ramoops@0"))

    def test_neg_region_base(self):
        with self.assertRaises(ValueError):
            validate_design(self.mutated(region_base=0x40000000))

    def test_neg_region_size(self):
        with self.assertRaises(ValueError):
            validate_design(self.mutated(region_size=0x100000))

    def test_neg_record_size(self):
        with self.assertRaises(ValueError):
            validate_design(self.mutated(record_size=0x10000))

    def test_neg_console_size(self):
        with self.assertRaises(ValueError):
            validate_design(self.mutated(console_size=0x10000))

    def test_neg_ftrace_pmsg_ecc(self):
        for kw in ({"ftrace_size": 4096}, {"pmsg_size": 4096}, {"ecc": 16}):
            with self.assertRaises(ValueError):
                validate_design(self.mutated(**kw))

    def test_neg_dt_okay(self):
        with self.assertRaises(ValueError):
            validate_design(self.mutated(dt_node_status="okay"))

    def test_neg_compatible_claim(self):
        with self.assertRaises(ValueError):
            validate_design(self.mutated(compatible_claim="ramoops"))

    def test_neg_write_enabled(self):
        with self.assertRaises(ValueError):
            validate_design(self.mutated(write_enabled=True))

    def test_neg_panic_and_sysfs_and_reserved(self):
        for kw in ({"panic_trigger": True}, {"sysfs_write": True},
                   {"reserved_memory_claim": True}):
            with self.assertRaises(ValueError):
                validate_design(self.mutated(**kw))

    def test_neg_unknown_key(self):
        with self.assertRaises(ValueError):
            validate_design(self.mutated(extra=1))

    def test_neg_missing_key(self):
        d = canonical_design()
        del d["region"]
        with self.assertRaises(ValueError):
            validate_design(d)

    def test_neg_not_dict(self):
        with self.assertRaises(ValueError):
            validate_design(None)

    def test_neg_attempt_write(self):
        with self.assertRaises(PermissionError):
            attempt_write(b"data")

    def test_neg_attempt_panic(self):
        with self.assertRaises(PermissionError):
            attempt_panic_trigger()

    def test_neg_attempt_region_assign(self):
        with self.assertRaises(PermissionError):
            attempt_region_assign(base=0, size=4096)

    def test_neg_layout_overflow(self):
        with self.assertRaises(ValueError):
            check_hypothetical_layout(4096, {"record": 8192})

    def test_neg_layout_unaligned_and_unknown(self):
        with self.assertRaises(ValueError):
            check_hypothetical_layout(8192, {"record": 1000})
        with self.assertRaises(ValueError):
            check_hypothetical_layout(8192, {"bogus": 4096})


if __name__ == "__main__":
    unittest.main()
