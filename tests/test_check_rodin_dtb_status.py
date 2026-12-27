#!/usr/bin/env python3
"""Positives + negatives for check_rodin_dtb_status.py (lane05, NAO-FLASHABLE).

Run: python3 -m unittest test_check_rodin_dtb_status -v
Real-tree test uses the consolidated repo read-only if present; it never
writes there (cpp output goes to a temp dir).  No dtc/fdtget needed.
"""
import copy
import os
import struct
import subprocess
import sys
import tempfile
import unittest

import importlib.util
HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location(
    "check_rodin_dtb_status",
    os.path.join(HERE, "..", "scripts", "check-rodin-dtb-status.py"))
chk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(chk)

REPO = os.path.abspath(os.path.join(HERE, ".."))


# ------------------------------------------------------- synthetic DTB build
def build_dtb(tree):
    """tree: nested dict name -> {'props': {k: bytes}, 'kids': {...}}."""
    strings, offsets = b"", {}

    def name_off(name):
        nonlocal strings
        if name not in offsets:
            offsets[name] = len(strings)
            strings += name.encode() + b"\0"
        return offsets[name]

    def emit(name, node):
        out = struct.pack(">I", 1) + name.encode() + b"\0"
        out += b"\0" * (-len(out) % 4)
        for key, val in node.get("props", {}).items():
            out += struct.pack(">3I", 3, len(val), name_off(key)) + val
            out += b"\0" * (-len(val) % 4)
        for kid, sub in node.get("kids", {}).items():
            out += emit(kid, sub)
        return out + struct.pack(">I", 2)

    struct_block = emit("", tree) + struct.pack(">I", 9)
    off_struct, off_strings = 40, 40 + len(struct_block)
    total = off_strings + len(strings)
    header = struct.pack(">10I", 0xD00DFEED, total, off_struct,
                         off_strings, 40, 17, 16, 0,
                         len(strings), len(struct_block))
    return header + struct_block + strings


def S(text):
    return text.encode() + b"\0"


def CELLS(*vals):
    return struct.pack(">%dI" % len(vals), *vals)


def good_tree():
    pools = {name: {"props": {"status": S("disabled")}}
             for name in ("mkp-kernel-code-protection-memory",
                          "ccci-dpmaif-cache-memory",
                          "ccci-dpmaif-nocache-memory",
                          "ssmr-reserved-cma-memory")}
    pools["pmsg@6ec00000"] = {"props": {"reg": CELLS(0, 0x6EC00000,
                                                     0, 0x410000)}}
    soc = {"serial@11001000": {"props": {"compatible": S("mediatek,mt6577-uart"),
                                         "reg": CELLS(0, 0x11001000, 0, 0x1000),
                                         "status": S("okay")}}}
    for i in (2, 3, 4):
        soc["serial@1100%d000" % i] = {"props": {"status": S("disabled")}}
    soc["ufshci@112b0000"] = {"props": {"compatible": S("mediatek,mt8195-ufshci"),
                                        "reg": CELLS(0, 0x112B0000, 0, 0x1000),
                                        "status": S("disabled")}}
    soc["gpu@13000000"] = {"props": {"status": S("disabled")}}
    return {"props": {"compatible": S("xiaomi,rodin")},
            "kids": {
                "aliases": {"props": {
                    "serial%d" % i: S("/soc/serial@1100%d000" % (i + 1))
                    for i in range(4)}},
                "chosen": {"props": {
                    "stdout-path": S("serial0:921600n8"),
                    "bootargs": S("earlycon=mtk8250,mmio32,0x11001000 "
                                  "console=ttyS0,921600n8")}},
                "reserved-memory": {"kids": pools},
                "soc": {"props": {"compatible": S("simple-bus")},
                        "kids": soc}}}


def check_tree(tree):
    return chk.check(chk.normalise_dtb(chk.parse_dtb(build_dtb(tree))))


class TestDtbPositive(unittest.TestCase):
    def test_good_tree_passes(self):
        self.assertEqual(check_tree(good_tree()), [])

    def test_structural_implicit_okay_allowed(self):
        tree = good_tree()
        tree["kids"]["cpus"] = {"kids": {"cpu@0": {"props": {
            "compatible": S("arm,cortex-a55"), "reg": CELLS(0)}}}}
        tree["kids"]["interrupt-controller@c400000"] = {"props": {
            "compatible": S("arm,gic-v3"), "reg": CELLS(0, 0x0C400000, 0, 0x10000)}}
        self.assertEqual(check_tree(tree), [])


class TestDtbNegatives(unittest.TestCase):
    def mutate(self, fn):
        tree = copy.deepcopy(good_tree())
        fn(tree)
        self.assertNotEqual(check_tree(tree), [])

    def soc(self, tree):
        return tree["kids"]["soc"]["kids"]

    def test_extra_okay_unchecked_by_old_script(self):
        # ufsphy-style flip: node the old hardcoded list never sampled.
        self.mutate(lambda t: self.soc(t).__setitem__(
            "ufsphy@112a0000", {"props": {"status": S("okay")}}))

    def test_single_okay_but_wrong_node(self):
        # Old script counted okay==1 and passed even if it was the GPU.
        def fn(t):
            self.soc(t)["serial@11001000"]["props"]["status"] = S("disabled")
            self.soc(t)["gpu@13000000"]["props"]["status"] = S("okay")
        self.mutate(fn)

    def test_uart0_missing_status_implicit(self):
        self.mutate(lambda t: self.soc(t)["serial@11001000"]
                    ["props"].pop("status"))

    def test_uart1_okay(self):
        self.mutate(lambda t: self.soc(t)["serial@11002000"]
                    ["props"].__setitem__("status", S("okay")))

    def test_legacy_status_ok_probes(self):
        self.mutate(lambda t: self.soc(t)["gpu@13000000"]
                    ["props"].__setitem__("status", S("ok")))

    def test_status_fail_and_empty(self):
        for value in ("fail", "", "Okay", "disabled "):
            with self.subTest(value=value):
                self.mutate(lambda t, v=value: self.soc(t)["gpu@13000000"]
                            ["props"].__setitem__("status", S(v)))

    def test_implicit_okay_peripheral_no_status(self):
        self.mutate(lambda t: self.soc(t).__setitem__("mmc@11242000", {
            "props": {"compatible": S("mediatek,mt6899-mmc"),
                      "reg": CELLS(0, 0x11242000, 0, 0x1000)}}))

    def test_regulator_always_on_elsewhere(self):
        self.mutate(lambda t: self.soc(t).__setitem__("regulator-x", {
            "props": {"status": S("disabled"), "regulator-always-on": b""}}))

    def test_regulator_boot_on_under_disabled_parent(self):
        def fn(t):
            self.soc(t)["gpu@13000000"]["kids"] = {
                "vusb": {"props": {"regulator-boot-on": b""}}}
        self.mutate(fn)

    def test_reserved_pool_enabled(self):
        self.mutate(lambda t: t["kids"]["reserved-memory"]["kids"]
                    ["ssmr-reserved-cma-memory"]["props"]
                    .__setitem__("status", S("okay")))

    def test_reserved_pool_missing(self):
        self.mutate(lambda t: t["kids"]["reserved-memory"]["kids"]
                    .pop("mkp-kernel-code-protection-memory"))

    def test_pmsg_reg_changed(self):
        self.mutate(lambda t: t["kids"]["reserved-memory"]["kids"]
                    ["pmsg@6ec00000"]["props"]
                    .__setitem__("reg", CELLS(0, 0x6EC00000, 0, 0x1000)))

    def test_lk_reserved_region_described(self):
        self.mutate(lambda t: t["kids"]["reserved-memory"]["kids"]
                    .__setitem__("scp_share@0", {"props": {
                        "reg": CELLS(0, 0x50000000, 0, 0x100000)}}))

    def test_chosen_points_elsewhere(self):
        self.mutate(lambda t: t["kids"]["chosen"]["props"]
                    .__setitem__("stdout-path", S("serial1:115200n8")))

    def test_bootargs_wrong_uart(self):
        self.mutate(lambda t: t["kids"]["chosen"]["props"].__setitem__(
            "bootargs", S("earlycon=mtk8250,mmio32,0x11002000")))

    def test_bootargs_exact_pin(self):
        # Every mutant keeps the uart0 address substring the old R6
        # looked for; all must still fail the exact binding const.
        good = ("earlycon=mtk8250,mmio32,0x11001000 "
                "console=ttyS0,921600n8")
        for bad in ("foo=0x11001000",
                    "earlycon=mtk8250,mmio32,0x11001000",
                    good.replace("console=ttyS0,921600n8",
                                 "console=ttynull"),
                    good.replace("ttyS0,921600n8", "ttyS1,115200n8"),
                    good + " root=/dev/mmcblk0p1 init=/bin/sh",
                    good + " ramoops.mem_address=0x6ec00000",
                    good + " loglevel=0 panic=-1"):
            with self.subTest(bootargs=bad):
                self.mutate(lambda t, b=bad: t["kids"]["chosen"]
                            ["props"].__setitem__("bootargs", S(b)))

    def test_stdout_path_exact_pin(self):
        for bad in ("serial0:115200n8", "serial01:921600n8",
                    "serial0", "/soc/serial@11001000:115200n8"):
            with self.subTest(stdout_path=bad):
                self.mutate(lambda t, b=bad: t["kids"]["chosen"]
                            ["props"].__setitem__("stdout-path", S(b)))


class TestDtbMalformed(unittest.TestCase):
    def test_empty_and_short(self):
        for blob in (b"", b"\xd0\x0d", b"false", b"\0" * 64):
            with self.subTest(blob=blob[:8]):
                with self.assertRaises(chk.Fail):
                    chk.parse_dtb(blob)

    def test_bad_magic(self):
        blob = bytearray(build_dtb(good_tree()))
        blob[0] ^= 0xFF
        with self.assertRaises(chk.Fail):
            chk.parse_dtb(bytes(blob))

    def test_truncated(self):
        blob = build_dtb(good_tree())
        with self.assertRaises(chk.Fail):
            chk.parse_dtb(blob[:len(blob) // 2])

    def test_bool_and_wrong_types(self):
        for blob in (True, 1, None, "dtb"):
            with self.subTest(blob=blob):
                with self.assertRaises(chk.Fail):
                    chk.parse_dtb(blob)


DTS_GOOD = """
/dts-v1/;
/ {
    aliases { serial0 = &uart0; serial1 = &uart1;
              serial2 = &uart2; serial3 = &uart3; };
    chosen { stdout-path = "serial0:921600n8";
             bootargs = "earlycon=mtk8250,mmio32,0x11001000 console=ttyS0,921600n8"; };
    reserved-memory {
        mkp-kernel-code-protection-memory { status = "disabled"; };
        ccci-dpmaif-cache-memory { status = "disabled"; };
        ccci-dpmaif-nocache-memory { status = "disabled"; };
        ssmr-reserved-cma-memory { status = "disabled"; };
        pmsg@6ec00000 { reg = <0x0 0x6ec00000 0x0 0x410000>; };
    };
    soc {
        uart0: serial@11001000 { compatible = "mediatek,mt6577-uart";
            reg = <0 0x11001000 0 0x1000>; status = "disabled"; };
        uart1: serial@11002000 { status = "disabled"; };
        uart2: serial@11003000 { status = "disabled"; };
        uart3: serial@11004000 { status = "disabled"; };
        ufsphy@112a0000 { compatible = "mediatek,ufsphy";
            reg = <0 0x112a0000 0 0x1000>; status = "disabled"; };
    };
};
&uart0 { status = "okay"; };
"""


class TestDtsSource(unittest.TestCase):
    def test_good_source_last_status_wins(self):
        self.assertEqual(chk.check(chk.parse_dts(DTS_GOOD)), [])

    def test_override_flips_unchecked_node(self):
        bad = DTS_GOOD + '\n&uart1 { status = "okay"; };\n'
        self.assertNotEqual(chk.check(chk.parse_dts(bad)), [])

    def test_unknown_label_override_fails_closed(self):
        with self.assertRaises(chk.Fail):
            chk.parse_dts(DTS_GOOD + '\n&nope { status = "okay"; };\n')

    def test_empty_and_unbalanced(self):
        for text in ("", "   ", "/ { soc { ", "/ }; };"):
            with self.subTest(text=text):
                with self.assertRaises(chk.Fail):
                    chk.parse_dts(text)


class TestAuditScript(unittest.TestCase):
    def test_coverage_gap_detected(self):
        nodes = chk.parse_dts(DTS_GOOD)
        script = ("for path in /soc/serial@11001000 /soc/ghost@0; do :; done\n"
                  "serial@1100\n")
        _listed, unchecked, stale = chk.audit_script(script, nodes)
        self.assertIn("/soc/ufsphy@112a0000", unchecked)
        self.assertIn("/soc/ghost@0", stale)


@unittest.skipUnless(os.path.isdir(REPO), "consolidated repo absent")
class TestRealTree(unittest.TestCase):
    def test_real_dts_census_and_old_script_coverage(self):
        dtsdir = os.path.join(REPO, "arch/arm64/boot/dts/mediatek")
        with tempfile.TemporaryDirectory() as tmp:
            pre = os.path.join(tmp, "pre.dts")
            subprocess.run(
                ["cpp", "-nostdinc", "-undef", "-x", "assembler-with-cpp",
                 "-I", dtsdir, "-I", os.path.join(REPO, "include"),
                 os.path.join(dtsdir, "mt6899-rodin.dts"), "-o", pre],
                check=True, capture_output=True, text=True, timeout=60)
            with open(pre) as fh:
                nodes = chk.parse_dts(fh.read())
        # The real tree itself is clean: 1 okay (uart0), rest disabled.
        self.assertEqual(chk.check(nodes), [])
        status = {p: r["status"] for p, r in nodes.items() if "status" in r}
        self.assertEqual([p for p, s in status.items() if s == "okay"],
                         [chk.UART0])
        self.assertGreaterEqual(len(status), 150)
        # Build script delegates to total-tree checkers (not a sampled
        # path list), so the audit must report full coverage.
        with open(os.path.join(REPO, "scripts/build-rodin-dtb.sh")) as fh:
            script = fh.read()
        listed, unchecked, stale = chk.audit_script(script, nodes)
        self.assertEqual((unchecked, stale), ([], []))
        self.assertIn("check-rodin-dtb-status.py", script)
        # Floors pass on the real census, fail on a stub.
        self.assertEqual(chk.check(nodes, floors=True), [])
        self.assertNotEqual(chk.check({}, floors=True), [])
        print("\nreal census: %d status nodes, script lists %d, "
              "unchecked %d" % (len(status), len(listed), len(unchecked)))


if __name__ == "__main__":
    unittest.main()


class TestLane04Mutations(unittest.TestCase):
    """Whole-tree hardening: each mutation must be caught."""
    def soc(self, tree):
        return tree["kids"]["soc"]["kids"]

    def mutate(self, fn):
        tree = copy.deepcopy(good_tree()); fn(tree)
        self.assertNotEqual(check_tree(tree), [])

    def test_chosen_deleted(self):
        self.mutate(lambda t: t["kids"].pop("chosen"))

    def test_alias_serial0_repointed_uart1(self):
        self.mutate(lambda t: t["kids"]["aliases"]["props"]
                    .__setitem__("serial0", S("/soc/serial@11002000")))

    def test_aliases_deleted(self):
        self.mutate(lambda t: t["kids"].pop("aliases"))

    def test_uart0_reg_readdressed(self):
        self.mutate(lambda t: self.soc(t)["serial@11001000"]["props"]
                    .__setitem__("reg", CELLS(0, 0x11002000, 0, 0x1000)))

    def test_uart0_compatible_swapped(self):
        self.mutate(lambda t: self.soc(t)["serial@11001000"]["props"]
                    .__setitem__("compatible", S("mediatek,mt6899-uart")))

    def test_implicit_compatible_without_reg(self):
        self.mutate(lambda t: self.soc(t).__setitem__(
            "sound", {"props": {"compatible": S("mediatek,mt6899-afe")}}))

    def test_status_multi_string_dtb(self):
        tree = copy.deepcopy(good_tree())
        self.soc(tree)["gpu@13000000"]["props"]["status"] = \
            b"disabled\0okay\0"
        with self.assertRaises(chk.Fail):
            check_tree(tree)

    def test_delete_property_dts_fails_closed(self):
        with self.assertRaises(chk.Fail):
            chk.parse_dts(DTS_GOOD +
                          '\n&uart1 { /delete-property/ status; };\n')

    def test_audit_comment_only_delegation_not_coverage(self):
        nodes = chk.parse_dts(DTS_GOOD)
        script = "# check-rodin-dtb-status.py \"$dtb\"\n"
        _l, unchecked, _s = chk.audit_script(script, nodes)
        self.assertTrue(unchecked)

    # R9 lane04 coord-0015: larb-cells no checker dtb
    def _larb(self, tree, cells=1, lid=0, compat="mediatek,mt6899-smi-larb"):
        props = {"compatible": S(compat), "status": S("disabled"),
                 "mediatek,larb-id": CELLS(lid)}
        if cells is not None:
            props["#mediatek,larb-cells"] = CELLS(cells)
        self.soc(tree)["smi-larb0@1440c000"] = {"props": props}

    def test_larb_valido_passa(self):
        tree = copy.deepcopy(good_tree()); self._larb(tree)
        self.assertEqual(check_tree(tree), [])

    def test_larb_cells_dois_fail(self):
        self.mutate(lambda t: self._larb(t, cells=2))

    def test_larb_cells_ausente_fail(self):
        self.mutate(lambda t: self._larb(t, cells=None))

    def test_larb_id_gap_seis_fail(self):
        self.mutate(lambda t: self._larb(t, lid=6))

    def test_larb_cells_fora_de_larb_fail(self):
        self.mutate(lambda t: self.soc(t)["gpu@13000000"]["props"]
                    .__setitem__("#mediatek,larb-cells", CELLS(1)))

    def test_iommu_cells_dois_fail(self):
        def fn(t):
            self.soc(t)["iommu@1e816000"] = {"props": {
                "compatible": S("mediatek,mt6899-disp-iommu"),
                "status": S("disabled"), "#iommu-cells": CELLS(2)}}
        self.mutate(fn)

    def test_common_mt6991_id_errado_fail(self):
        def fn(t):
            self.soc(t)["smi-sysram-comm@1e806000"] = {"props": {
                "compatible": S("mediatek,mt6991-smi-common"),
                "status": S("disabled"),
                "mediatek,common-id": CELLS(0)}}
        self.mutate(fn)

    def test_dts_parser_enxerga_larb_cells(self):
        nodes = chk.parse_dts(
            "/dts-v1/; / { soc { smi-larb0@1440c000 {"
            ' compatible = "mediatek,mt6899-smi-larb";'
            " #mediatek,larb-cells = <2>; mediatek,larb-id = <0>;"
            ' status = "disabled"; }; }; };')
        rec = nodes["/soc/smi-larb0@1440c000"]
        self.assertEqual(rec["#mediatek,larb-cells"], (2,))
        self.assertTrue(any(e.startswith("R9")
                            for e in chk.check(nodes)))

    def test_audit_real_delegation_is_coverage(self):
        nodes = chk.parse_dts(DTS_GOOD)
        script = 'python3 "$root/scripts/check-rodin-dtb-status.py" "$dtb"\n'
        _l, unchecked, stale = chk.audit_script(script, nodes)
        self.assertEqual((unchecked, stale), ([], []))
