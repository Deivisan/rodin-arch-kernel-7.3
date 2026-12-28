#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Tests for check-rodin-status-coverage.py (fail-closed, no push).

dtc/fdtget are absent on this VM, so the checker is exercised
against faithful fakes generated from the same node map: fake dtc
prints the decompiled DTS, fake fdtget answers -l/status from the
map.  Disagreement tests tamper with one fake only.  On a host
with real dtc/fdtget (local build machine) the same checker runs on the
real DTB via build-rodin-dtb.sh.

Negative centrepiece: flipping ANY node to "okay" -- including a
deep filler node that was never on the old hardcoded list in
build-rodin-dtb.sh -- must be rejected (total, not partial,
coverage), as must an implicitly enabled no-status peripheral.
Run: python3 -m unittest -v test_check_rodin_status_coverage
"""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
CHECKER = HERE.parent / "scripts" / "check-rodin-status-coverage.py"


def base_nodes():
    """Node map shaped like the real tree, above the anti-partial
    floors (>=300 total, >=100 disabled)."""
    nodes = {
        "/": None, "/aliases": None, "/chosen": None,
        "/clk13m": None, "/clk26m": None,
        "/interrupt-controller@c400000": None,
        "/memory@40000000": None, "/odm": None, "/psci": None,
        "/reserved-memory": None,
        "/reserved-memory/pmsg@6ec00000": None,
        "/timer": None, "/soc": None,
        "/cpus": None, "/cpus/cpu@0": None,
        "/thermal-zones": None, "/thermal-zones/soc": None,
        "/soc/serial@11001000": "okay",       # uart0, sole okay
        "/soc/serial@11002000": "disabled",
        "/soc/serial@11003000": "disabled",
        "/soc/serial@11004000": "disabled",
        "/soc/spmi@1cc04000": "disabled",
        "/soc/spmi@1cc04000/regulators": None,      # inert subtree
        "/soc/spmi@1cc04000/regulators/vusb": None,  # inert subtree
    }
    for i in range(160):
        nodes[f"/soc/filler@{i:x}"] = "disabled"
    for i in range(150):
        nodes[f"/soc/spmi@1cc04000/regulators/reg{i}"] = None
    return nodes


def to_dts(nodes):
    children = {}
    for path in nodes:
        if path == "/":
            continue
        parent = path.rsplit("/", 1)[0] or "/"
        children.setdefault(parent, []).append(path)

    def emit(path, depth):
        name = "/" if path == "/" else path.rsplit("/", 1)[1]
        pad = "\t" * depth
        lines = [f"{pad}{name} {{"]
        if nodes[path] is not None:
            lines.append(f'{pad}\tstatus = "{nodes[path]}";')
        for child in sorted(children.get(path, [])):
            lines.extend(emit(child, depth + 1))
        lines.append(f"{pad}}};")
        return lines

    return "/dts-v1/;\n" + "\n".join(emit("/", 0)) + "\n"


def make_fake_fdtget(nodes):
    """POSIX-sh fdtget fake (fast: the checker calls it per node)."""
    children = {}
    for path in nodes:
        if path != "/":
            parent = path.rsplit("/", 1)[0] or "/"
            children.setdefault(parent, []).append(
                path.rsplit("/", 1)[1])
    lines = ["#!/bin/sh", 'if [ "$1" = "-l" ]; then',
             '  case "$3" in']
    for path in sorted(nodes):
        kids = " ".join(sorted(children.get(path, [])))
        lines.append(f'    "{path}") printf "%s\\n" {kids} ;;'
                     if kids else f'    "{path}") ;;')
    lines += ["    *) exit 1 ;;", "  esac", "  exit 0", "fi",
              '[ "$3" = "status" ] || exit 1', 'case "$2" in']
    for path, status in sorted(nodes.items()):
        if status is not None:
            lines.append(f'  "{path}") echo "{status}" ;;')
    lines += ["  *) exit 1 ;;", "esac"]
    return "\n".join(lines) + "\n"


class CoverageTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="orch1-03-status-"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.dtb = self.tmp / "mt6899-rodin.dtb"
        self.dtb.write_bytes(bytes.fromhex("d00dfeed") + b"\x00" * 64)

    def run_checker(self, nodes, dtc_nodes=None, fdtget_nodes=None,
                    env_extra=None, dtb=None):
        dtc_nodes = nodes if dtc_nodes is None else dtc_nodes
        fdtget_nodes = nodes if fdtget_nodes is None else fdtget_nodes
        fake_dtc = self.tmp / "dtc"
        fake_dtc.write_text("#!/bin/sh\ncat <<'EOF'\n"
                            + to_dts(dtc_nodes) + "EOF\n")
        fake_fdtget = self.tmp / "fdtget"
        fake_fdtget.write_text(make_fake_fdtget(fdtget_nodes))
        fake_dtc.chmod(0o755)
        fake_fdtget.chmod(0o755)
        env = dict(os.environ, DTC=str(fake_dtc),
                   FDTGET=str(fake_fdtget))
        env.update(env_extra or {})
        return subprocess.run(
            [sys.executable, str(CHECKER), str(dtb or self.dtb)],
            capture_output=True, text=True, timeout=120, env=env)

    def assert_pass(self, nodes, **kw):
        r = self.run_checker(nodes, **kw)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("PASS", r.stdout)
        return r

    def assert_rejected(self, why, nodes, **kw):
        r = self.run_checker(nodes, **kw)
        self.assertNotEqual(r.returncode, 0,
                            f"{why}: checker passed\n{r.stdout}")
        self.assertIn("FAIL", r.stdout, f"{why}: no FAIL\n{r.stdout}")
        return r

    # ---- positive -------------------------------------------------
    def test_full_tree_passes_with_counts(self):
        r = self.assert_pass(base_nodes())
        self.assertIn("okay=1", r.stdout)
        self.assertIn("disabled=164", r.stdout)

    # ---- negative: flips (total coverage, not the old list) -------
    def test_flip_uart1_okay_rejected(self):
        n = base_nodes()
        n["/soc/serial@11002000"] = "okay"
        self.assert_rejected("uart1 flip", n)

    def test_flip_deep_unlisted_node_okay_rejected(self):
        # filler@9f was never on build-rodin-dtb.sh's hardcoded list;
        # the old partial check would have passed this.
        n = base_nodes()
        n["/soc/filler@9f"] = "okay"
        r = self.assert_rejected("unlisted flip", n)
        self.assertIn("/soc/filler@9f", r.stdout)

    def test_uart0_disabled_rejected(self):
        n = base_nodes()
        n["/soc/serial@11001000"] = "disabled"
        self.assert_rejected("zero okay", n)

    def test_uart0_status_removed_rejected(self):
        n = base_nodes()
        n["/soc/serial@11001000"] = None  # implicitly enabled
        self.assert_rejected("uart0 implicit", n)

    def test_new_implicit_peripheral_rejected(self):
        n = base_nodes()
        n["/soc/newdev@12300000"] = None  # no status, enabled parent
        r = self.assert_rejected("implicit peripheral", n)
        self.assertIn("implicitly enabled", r.stdout)

    def test_ok_alias_and_fail_status_rejected(self):
        for value in ("ok", "fail", "fail-sss", ""):
            n = base_nodes()
            n["/soc/filler@1"] = value
            self.assert_rejected(f"status={value!r}", n)

    def test_uart_sibling_missing_rejected(self):
        n = base_nodes()
        del n["/soc/serial@11004000"]
        self.assert_rejected("uart3 missing", n)

    def test_partial_stub_dtb_rejected(self):
        n = {"/": None, "/soc": None,
             "/soc/serial@11001000": "okay",
             "/soc/serial@11002000": "disabled",
             "/soc/serial@11003000": "disabled",
             "/soc/serial@11004000": "disabled"}
        self.assert_rejected("stub below floors", n)

    # ---- negative: tools / input, fail closed ----------------------
    def test_missing_fdtget_rejected(self):
        self.assert_rejected("no fdtget", base_nodes(),
                             env_extra={"FDTGET": "/nonexistent/fdtget"})

    def test_missing_dtc_rejected(self):
        self.assert_rejected("no dtc", base_nodes(),
                             env_extra={"DTC": "/nonexistent/dtc"})

    def test_non_dtb_and_empty_rejected(self):
        text = self.tmp / "fake.dtb"
        text.write_text("/dts-v1/; / { };")
        self.assert_rejected("text input", base_nodes(), dtb=text)
        empty = self.tmp / "empty.dtb"
        empty.write_bytes(b"")
        self.assert_rejected("empty input", base_nodes(), dtb=empty)
        self.assert_rejected("missing input", base_nodes(),
                             dtb=self.tmp / "nope.dtb")

    def test_dtc_fdtget_disagreement_rejected(self):
        n = base_nodes()
        tampered = dict(n, **{"/soc/filler@2": "okay"})
        self.assert_rejected("fdtget sees flip dtc hides", n,
                             fdtget_nodes=tampered)
        extra = dict(n, **{"/soc/ghost@0": "disabled"})
        self.assert_rejected("fdtget extra node", n, fdtget_nodes=extra)


if __name__ == "__main__":
    unittest.main()
