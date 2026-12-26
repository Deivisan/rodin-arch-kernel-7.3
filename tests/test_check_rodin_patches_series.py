#!/usr/bin/env python3
"""Series checker fail-closed (NAO-FLASHABLE). Pos lane 23 a
serie tem 128 patches (0127 header + 0128 registro pmdomain,
git am provado); restam 2 bloqueios reais pinados aqui:
ZERO_FROM_HASH do 0125 e o gate PROPOSTO 0113-0122. Ninguem
'conserta' regenerando SHA/series sobre patch incompleto."""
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
        self.assertIn("ZERO_FROM_HASH", out)
        self.assertIn("ENABLE_PROPOSTO_GATE", out)
        self.assertIn("RESULT FAIL 2", out)
        self.assertIn("128 patches efetivos", out)

    def test_ack_gate_leaves_only_zero_from_hash(self):
        rc, out = run("--patches-dir", str(PATCHES),
                      "--acknowledge-proposto-gate")
        self.assertEqual(rc, 1)
        self.assertIn("ZERO_FROM_HASH", out)
        self.assertNotIn("SCPSYS_HEADER_NOT_IN_PATCH", out)
        self.assertIn("RESULT FAIL 1", out)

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
