#!/usr/bin/env python3
"""Lane10: series checker is fail-closed; real series stays broken
on purpose until 0123/0125/0127 are regenerated (NAO-FLASHABLE).
This test pins that state so nobody 'fixes' it by regenerating
SHA/series over incomplete patches, and that a clean fixture
passes (checker is not a tautology)."""
import hashlib
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHECKER = ROOT / "scripts/check-rodin-patches-series.py"
PATCHES = ROOT / "patches/rodin"


def run(*args):
    r = subprocess.run([sys.executable, str(CHECKER), *args],
                       capture_output=True, text=True, timeout=55)
    return r.returncode, r.stdout + r.stderr


class Series(unittest.TestCase):
    def test_real_series_fails_closed(self):
        rc, out = run("--patches-dir", str(PATCHES))
        self.assertEqual(rc, 1)
        self.assertIn("DUP_PREFIX", out)
        self.assertIn("ENABLE_PROPOSTO_GATE", out)

    def test_proposed_map_leaves_only_content_blockers(self):
        rc, out = run("--patches-dir", str(PATCHES),
                      "--map", str(PATCHES / "renumber-map.proposed.tsv"),
                      "--acknowledge-proposto-gate")
        self.assertEqual(rc, 1)
        for tag in ("ZERO_FROM_HASH", "SCPSYS_HEADER_NOT_IN_PATCH",
                    "DUP_GT9916R_OF_MATCH"):
            self.assertIn(tag, out)
        self.assertIn("RESULT FAIL 3", out)

    def test_clean_fixture_passes_and_tamper_fails(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            body = ("From abc123 Mon Sep 17 00:00:00 2001\n"
                    "Subject: [PATCH 1/1] x\n\n---\n")
            (d / "0001-x.patch").write_text(body)
            (d / "series").write_text("0001-x.patch\n")
            sha = hashlib.sha256(body.encode()).hexdigest()
            (d / "SHA256SUMS").write_text(f"{sha}  0001-x.patch\n")
            rc, out = run("--patches-dir", str(d))
            self.assertEqual(rc, 0, out)
            (d / "0001-x.patch").write_text(body + "tamper\n")
            rc, out = run("--patches-dir", str(d))
            self.assertEqual(rc, 1)
            self.assertIn("SHA_MISMATCH", out)


if __name__ == "__main__":
    unittest.main()
