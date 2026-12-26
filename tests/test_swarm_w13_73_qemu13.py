import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/w13-73-qemu13"
sys.path.insert(0, str(LANE))
from qemu13_render import render, render_sha256, verify_rendered  # noqa: E402
from qemu13_spec import Reject, load_spec_bytes, load_spec_file, validate_spec  # noqa: E402

GOOD = json.loads((LANE / "fixtures/good.json").read_text())
MANIFEST = json.loads((LANE / "fixtures/manifest.json").read_text())


def rejected(spec):
    try:
        validate_spec(spec)
    except Reject as exc:
        return exc.code
    return None


class Qemu13Design(unittest.TestCase):
    def test_good_spec_renders(self):
        text = render(load_spec_file(LANE / "fixtures/good.json"))
        self.assertIn("workflow_dispatch:", text)
        self.assertIn("timeout 45 qemu-system-aarch64", text)

    def test_render_deterministic(self):
        a, b = render(GOOD), render(copy.deepcopy(GOOD))
        self.assertEqual(a, b)
        self.assertEqual(render_sha256(a), render_sha256(b))

    def test_complexity_budget(self):
        text = render(GOOD)
        self.assertLessEqual(len(text.splitlines()), 40)
        self.assertEqual(text.count("runs-on:"), 1)
        self.assertEqual(sum(1 for ln in text.splitlines()
                             if ln.startswith("      - ")), 3)

    def test_order_sha_qemu_grep_echo(self):
        text = render(GOOD)
        idx = [text.index(s) for s in
               ("sha256sum -c", "qemu-system-aarch64", "grep -q", "QEMU13_SMOKE_OK")]
        self.assertEqual(idx, sorted(idx))

    def test_no_rc_mask_or_write_in_render(self):
        text = render(GOOD)
        for tok in ("|| true", "continue-on-error", "if: always", "secrets.",
                    "write", "-dtb", "-drive", "accel=kvm", "/dev/null"):
            self.assertNotIn(tok, text)

    def test_all_negative_fixtures_rejected_with_code(self):
        negs = {k: v for k, v in MANIFEST.items() if k.startswith("neg-")}
        self.assertGreaterEqual(len(negs), 12)
        for name, want in sorted(negs.items()):
            with self.subTest(name=name):
                with self.assertRaises(Reject) as cm:
                    load_spec_file(LANE / "fixtures" / name)
                self.assertEqual(cm.exception.code, want["code"])

    def test_timeout_boundary_60_ok_61_rejected(self):
        self.assertIn("timeout 60 qemu", render({**GOOD, "timeout_s": 60}))
        self.assertEqual(rejected({**GOOD, "timeout_s": 61}),
                         "TIMEOUT_OUT_OF_RANGE")
        self.assertEqual(rejected({**GOOD, "timeout_s": 0}),
                         "TIMEOUT_OUT_OF_RANGE")

    def test_bool_and_string_false_rejected(self):
        self.assertEqual(rejected({**GOOD, "flashable": "false"}),
                         "FLASHABLE_NOT_FALSE")
        self.assertEqual(rejected({**GOOD, "hw_proof_percent": False}),
                         "HW_NOT_ZERO")
        self.assertEqual(rejected({**GOOD, "smp": True}), "SMP_OUT_OF_RANGE")

    def test_empty_binary_and_nonjson_rejected(self):
        for raw, code in ((b"", "SPEC_EMPTY_OR_TOO_BIG"),
                          (b"\x00{}", "SPEC_BINARY"),
                          (b"not json", "SPEC_NOT_JSON"),
                          (b"[]", "SPEC_NOT_OBJECT"),
                          (b"\xff\xfe{}", "SPEC_NOT_UTF8")):
            with self.subTest(code=code):
                with self.assertRaises(Reject) as cm:
                    load_spec_bytes(raw)
                self.assertEqual(cm.exception.code, code)

    def test_duplicate_key_rejected(self):
        raw = json.dumps(GOOD).encode().replace(
            b'"smp": 2', b'"smp": 2, "smp": 4')
        with self.assertRaises(Reject) as cm:
            load_spec_bytes(raw)
        self.assertEqual(cm.exception.code, "DUPLICATE_KEY")

    def test_tampered_render_rejected(self):
        text = render(GOOD).replace("grep -q", "grep -q")
        with self.assertRaises(Reject):
            verify_rendered(text + "          echo ok || true\n", GOOD)
        with self.assertRaises(Reject):  # sem grep do marcador
            verify_rendered("\n".join(
                ln for ln in text.splitlines() if "grep -q" not in ln), GOOD)

    def test_cli_check_rc_and_verdict(self):
        for name, rc in (("good.json", 0), ("neg-timeout-61.json", 3)):
            proc = subprocess.run(
                [sys.executable, str(LANE / "qemu13_check.py"), "check",
                 "--spec", str(LANE / "fixtures" / name)],
                capture_output=True, text=True, timeout=30)
            self.assertEqual(proc.returncode, rc, proc.stdout)
            out = json.loads(proc.stdout)
            self.assertIs(out["authorizes"], False)
            self.assertEqual(out["hw_proof_percent"], 0)
            self.assertEqual(out["marker"], "NAO-FLASHABLE")

    def test_cli_render_out_no_overwrite_no_traversal(self):
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "qemu13.yml"
            cmd = [sys.executable, str(LANE / "qemu13_check.py"), "render",
                   "--spec", str(LANE / "fixtures/good.json"),
                   "--out", str(out)]
            self.assertEqual(subprocess.run(cmd, capture_output=True,
                                            timeout=30).returncode, 0)
            self.assertIn("NAO-FLASHABLE", out.read_text())
            self.assertEqual(subprocess.run(cmd, capture_output=True,
                                            timeout=30).returncode, 3)
            bad = subprocess.run(cmd[:-1] + [str(Path(td) / ".." / "x.yml")],
                                 capture_output=True, text=True, timeout=30)
            self.assertEqual(bad.returncode, 3)

    def test_cli_missing_spec_fail_closed(self):
        proc = subprocess.run(
            [sys.executable, str(LANE / "qemu13_check.py"), "check",
             "--spec", str(LANE / "fixtures/nao-existe.json")],
            capture_output=True, text=True, timeout=30)
        self.assertEqual(proc.returncode, 3)
        self.assertEqual(json.loads(proc.stdout)["code"], "SPEC_UNREADABLE")


if __name__ == "__main__":
    unittest.main()
