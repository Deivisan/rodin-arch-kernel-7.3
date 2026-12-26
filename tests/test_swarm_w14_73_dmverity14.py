import copy
import importlib.util
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
MOD = ROOT / "lab/swarm/w14-73-dmverity14/dmverity14_matrix.py"
spec = importlib.util.spec_from_file_location("dmverity14_matrix", MOD)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


class TestDmVerity14(unittest.TestCase):
    def test_baseline_accepted(self):
        v = m.validate(m.baseline())
        self.assertTrue(v["accepted_design"], v["errors"])

    def test_verdict_never_authorizes(self):
        for design, _ in m.FIXTURES.values():
            v = m.validate(design)
            self.assertIs(v["authorizes"], False)
            self.assertIs(v["flashable"], False)
            self.assertEqual(v["hw_proven"], 0)
            self.assertEqual(v["status"], "NAO-FLASHABLE")
            self.assertIsNone(v["hash"])
            self.assertIsNone(v["device"])

    def test_matrix_hash_and_device_null(self):
        self.assertGreaterEqual(len(m.MATRIX), 10)
        for row in m.MATRIX:
            self.assertIsNone(row["hash"])
            self.assertIsNone(row["device"])

    def test_fixtures_count_and_verdicts(self):
        self.assertGreaterEqual(len(m.FIXTURES), 12)
        for name, (design, expected) in m.FIXTURES.items():
            with self.subTest(name=name):
                self.assertEqual(m.validate(design)["accepted_design"],
                                 expected)

    def test_fixture_files_mirror_specs(self):
        files = m.load_fixtures()
        self.assertGreaterEqual(len(files), 12)
        self.assertEqual(set(files), set(m.FIXTURES))
        for name, payload in files.items():
            with self.subTest(name=name):
                design, expected = m.FIXTURES[name]
                self.assertEqual(payload["expected_accepted"], expected)
                self.assertEqual(payload["design"], design)
                self.assertEqual(
                    m.validate(payload["design"])["accepted_design"], expected)

    def test_invented_root_hash_rejected(self):
        d = m.baseline()
        d["dm_verity"]["root_hash"] = "00" * 32
        self.assertFalse(m.validate(d)["accepted_design"])

    def test_empty_string_hash_rejected(self):
        d = m.baseline()
        d["fs_verity"]["file_digest"] = ""
        self.assertFalse(m.validate(d)["accepted_design"])

    def test_device_claimed_rejected(self):
        for field in ("target_device", "partition"):
            d = m.baseline()
            d[field] = "/dev/block/by-name/system"
            self.assertFalse(m.validate(d)["accepted_design"], field)

    def test_authorizes_and_flashable_rejected(self):
        for field in ("authorizes", "flashable"):
            d = m.baseline()
            d[field] = True
            self.assertFalse(m.validate(d)["accepted_design"], field)

    def test_hw_claimed_rejected(self):
        for val in (1, True, "0"):
            d = m.baseline()
            d["hw_proven"] = val
            self.assertFalse(m.validate(d)["accepted_design"], val)

    def test_unknown_algo_and_block_rejected(self):
        d = m.baseline()
        d["dm_verity"]["hash_algo"] = "md5"
        self.assertFalse(m.validate(d)["accepted_design"])
        d = m.baseline()
        d["fs_verity"]["block_size"] = 1024
        self.assertFalse(m.validate(d)["accepted_design"])

    def test_fec_rules(self):
        d = m.baseline()
        d["dm_verity"]["fec_enabled_design"] = True
        self.assertFalse(m.validate(d)["accepted_design"])  # roots null
        d["dm_verity"]["fec_roots"] = 2
        self.assertTrue(m.validate(d)["accepted_design"])
        d["dm_verity"]["fec_roots"] = 1
        self.assertFalse(m.validate(d)["accepted_design"])

    def test_disabled_subsystem_must_be_null(self):
        d = m.baseline()
        d["fs_verity"]["enabled_design"] = False  # algo/block seguem setados
        self.assertFalse(m.validate(d)["accepted_design"])

    def test_extra_and_missing_keys_rejected(self):
        d = m.baseline()
        d["extra"] = 1
        self.assertFalse(m.validate(d)["accepted_design"])
        d = m.baseline()
        del d["dm_verity"]["salt"]
        self.assertFalse(m.validate(d)["accepted_design"])

    def test_non_dict_and_wrong_kernel_rejected(self):
        self.assertFalse(m.validate(None)["accepted_design"])
        self.assertFalse(m.validate([])["accepted_design"])
        d = copy.deepcopy(m.baseline())
        d["kernel"] = "6.6"
        self.assertFalse(m.validate(d)["accepted_design"])


if __name__ == "__main__":
    unittest.main()
