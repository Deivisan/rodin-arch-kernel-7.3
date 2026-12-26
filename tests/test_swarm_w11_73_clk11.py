"""w11-73-clk11: parent/mux design, rates null. NAO-FLASHABLE, HW=0."""
import copy
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..",
                                "lab", "swarm", "w11-73-clk11"))
from clk11_parent_mux import chain_head, check  # noqa: E402


def clock(name, kind, parents, codes, reserved, width, parent,
          glitch=False, critical=False, frozen=False):
    return {"name": name, "kind": kind, "parents": parents, "codes": codes,
            "reserved_codes": reserved, "selector_width": width,
            "parent": parent, "glitch_free": glitch, "critical": critical,
            "frozen": frozen, "rate_hz": None}


def base():
    clocks = [
        clock("clk26m", "source", [], [], [], None, None, critical=True),
        clock("pll_main", "source", [], [], [], None, None, critical=True),
        clock("pll_alt", "source", [], [], [], None, None),
        # 3 parents in 2 bits: code 2 reserved, space fully partitioned.
        clock("top_bus", "mux", ["clk26m", "pll_main", "pll_alt"],
              [0, 1, 3], [2], 2, "pll_main", critical=True),
        clock("top_disp", "mux", ["clk26m", "pll_alt"], [0, 1], [], 1,
              "pll_alt", glitch=True),
        clock("bus_child", "mux", ["top_bus", "clk26m"], [1, 0], [], 1,
              "top_bus", frozen=True),
        clock("ao", "mux", ["clk26m", "pll_main"], [0, 1], [], 1,
              "clk26m", glitch=True, critical=True),
    ]
    sel = {c["name"]: c["parent"] for c in clocks}
    frz = {c["name"]: c["frozen"] for c in clocks}
    final_sel = dict(sel, top_disp="clk26m", ao="pll_main")
    return {
        "schema": "w11-73-clk11/v1", "nao_flashable": True,
        "hw_percent": 0, "authorizes": False,
        "qemu": {"declared": True, "executed": False, "timeout_s": 60},
        "limits": {"max_depth": 3, "max_fanout": 3},
        "clocks": clocks,
        "ops": [
            {"op": "select_parent", "t_us": 10, "clock": "top_disp",
             "parent": "clk26m", "rate_hz": None},
            {"op": "freeze", "t_us": 20, "clock": "top_disp"},
            {"op": "unfreeze", "t_us": 30, "clock": "top_disp"},
            {"op": "select_parent", "t_us": 40, "clock": "ao",
             "parent": "pll_main", "rate_hz": None},
        ],
        "initial": {"selections": sel, "frozen": frz},
        "final": {"selections": final_sel, "frozen": dict(frz)},
        "expect_head": None,
    }


def by_name(b, name):
    return next(c for c in b["clocks"] if c["name"] == name)


def strip_ops(b):
    """No ops; snapshots resynced to the (mutated) declared design."""
    b["ops"] = []
    sel = {c["name"]: c["parent"] for c in b["clocks"]}
    frz = {c["name"]: c["frozen"] for c in b["clocks"]}
    b["initial"] = {"selections": dict(sel), "frozen": dict(frz)}
    b["final"] = {"selections": dict(sel), "frozen": dict(frz)}
    return b


class TestClk11Pass(unittest.TestCase):
    def assertPass(self, b):
        r = check(b)
        self.assertEqual(r["verdict"], "OFFLINE_PASS_GATE_OPEN", r)
        self.assertFalse(r["authorizes"])
        self.assertFalse(r["gate_real_closed"])
        self.assertEqual(r["hw_percent"], 0)
        return r

    def test_base_pass_unpinned(self):
        r = self.assertPass(base())
        self.assertFalse(r["head_pinned"])
        self.assertIn("external_anchor", r["blocking_criteria"])

    def test_anchored_pass(self):
        b = base()
        b["expect_head"] = chain_head(b)
        r = self.assertPass(b)
        self.assertTrue(r["head_pinned"])
        self.assertNotIn("external_anchor", r["blocking_criteria"])

    def test_reserved_code_design_pass(self):
        b = strip_ops(base())  # top_bus keeps reserved code 2 of 2 bits
        self.assertPass(b)

    def test_wider_selector_with_reserved_pass(self):
        b = base()
        c = by_name(b, "top_disp")
        c["selector_width"], c["reserved_codes"] = 2, [2, 3]
        self.assertPass(b)

    def test_freeze_unfreeze_roundtrip_pass(self):
        b = base()
        b["ops"] = [{"op": "freeze", "t_us": 1, "clock": "ao"},
                    {"op": "unfreeze", "t_us": 2, "clock": "ao"}]
        strip = strip_ops(copy.deepcopy(b))
        b["initial"], b["final"] = strip["initial"], strip["final"]
        self.assertPass(b)

    def test_glitch_free_critical_select_pass(self):
        b = base()  # ao: critical + glitch_free, clk26m -> pll_main
        self.assertPass(b)

    def test_no_ops_pass(self):
        self.assertPass(strip_ops(base()))


class TestClk11FailClosed(unittest.TestCase):
    def assertCode(self, b, code):
        r = check(b)
        self.assertEqual(r["verdict"], "FAIL", r)
        self.assertEqual([e["code"] for e in r["errors"]], [code], r)
        self.assertFalse(r["authorizes"])

    def test_rate_not_null_clock_and_op(self):
        for mutate in (
                lambda b: by_name(b, "pll_main").update(rate_hz=832_000_000),
                lambda b: by_name(b, "top_bus").update(rate_hz=0),
                lambda b: by_name(b, "ao").update(rate_hz=False),
                lambda b: b["ops"][0].update(rate_hz="null")):
            b = base(); mutate(b)
            with self.subTest(mutate=mutate):
                self.assertCode(b, "RATE_NOT_NULL")

    def test_claims_and_qemu(self):
        cases = [
            (lambda b: b.update(authorizes=True), "CLAIM_AUTHORIZES"),
            (lambda b: b.update(hw_percent=1), "CLAIM_HW"),
            (lambda b: b.update(nao_flashable=False), "CLAIM_FLASHABLE"),
            (lambda b: b["qemu"].update(executed=True), "QEMU_EXECUTED"),
            (lambda b: b["qemu"].update(timeout_s=61), "QEMU_TIMEOUT"),
            (lambda b: b["qemu"].update(declared=False), "QEMU_NOT_DECLARED"),
        ]
        for mutate, code in cases:
            b = base(); mutate(b)
            with self.subTest(code=code):
                self.assertCode(b, code)

    def test_schema_strict(self):
        cases = [
            (lambda b: b.update(extra=1), "SCHEMA_KEYS"),
            (lambda b: by_name(b, "top_bus").update(selector_width=True),
             "SELECTOR_WIDTH"),
            (lambda b: by_name(b, "ao").update(critical=1), "CLOCK_FLAG"),
            (lambda b: b.update(clocks=[]), "CLOCKS_EMPTY"),
            (lambda b: b["ops"].append({"op": "gate_on", "t_us": 50,
                                         "clock": "ao"}), "OP_UNKNOWN"),
        ]
        for mutate, code in cases:
            b = base(); mutate(b)
            with self.subTest(code=code):
                self.assertCode(b, code)

    def test_parent_references(self):
        cases = [
            (lambda b: by_name(b, "top_disp").update(
                parents=["clk26m", "ghost"]), "PARENT_UNKNOWN"),
            (lambda b: by_name(b, "top_disp").update(
                parents=["top_disp", "pll_alt"]), "PARENT_SELF"),
            (lambda b: by_name(b, "top_disp").update(
                parents=["pll_alt", "pll_alt"]), "PARENT_DUPLICATE"),
            (lambda b: b["clocks"].append(copy.deepcopy(b["clocks"][0])),
             "CLOCK_DUPLICATE"),
        ]
        for mutate, code in cases:
            b = strip_ops(base()); mutate(b); strip_ops(b)
            with self.subTest(code=code):
                self.assertCode(b, code)

    def test_mux_shape_and_codes(self):
        def single(b):
            c = by_name(b, "top_disp")
            c.update(parents=["pll_alt"], codes=[0], reserved_codes=[1])
        def source_parents(b):
            by_name(b, "clk26m").update(parents=["pll_alt"])
        cases = [
            (single, "MUX_SINGLE_PARENT"),
            (source_parents, "SOURCE_WITH_PARENTS"),
            (lambda b: by_name(b, "top_bus").update(codes=[0, 1, 1]),
             "CODE_DUPLICATE"),
            (lambda b: by_name(b, "top_bus").update(reserved_codes=[]),
             "CODE_SPACE_NOT_PARTITIONED"),
            (lambda b: by_name(b, "top_bus").update(reserved_codes=[2, 3]),
             "CODE_RESERVED_OVERLAP"),
            (lambda b: by_name(b, "top_bus").update(selector_width=1),
             "SELECTOR_WIDTH"),
            (lambda b: by_name(b, "top_disp").update(parent="pll_main"),
             "SELECTED_NOT_IN_PARENTS"),
        ]
        for mutate, code in cases:
            b = base(); mutate(b); strip_ops(b)
            with self.subTest(code=code):
                self.assertCode(b, code)

    def test_cycle_and_descendant_option(self):
        b = base()
        c = by_name(b, "top_bus")
        c.update(parents=["clk26m", "bus_child", "pll_alt"],
                 parent="bus_child")
        self.assertCode(strip_ops(b), "PARENT_CYCLE")
        b = base()
        by_name(b, "top_bus").update(
            parents=["clk26m", "pll_main", "bus_child"])
        self.assertCode(strip_ops(b), "PARENT_DESCENDANT_OPTION")

    def test_depth_fanout_critical_chain(self):
        b = base(); b["limits"]["max_depth"] = 1
        self.assertCode(strip_ops(b), "DEPTH_EXCEEDED")
        b = base()
        for n in ("top_bus", "top_disp", "bus_child", "ao"):
            by_name(b, n)["parent"] = "clk26m"
        self.assertCode(strip_ops(b), "FANOUT_EXCEEDED")
        b = base()
        by_name(b, "ao")["parent"] = "clk26m"
        by_name(b, "top_bus")["parent"] = "pll_alt"  # critical->non-critical
        self.assertCode(strip_ops(b), "CRITICAL_PARENT")

    def test_select_op_rules(self):
        def op(clock, parent, t=10):
            return {"op": "select_parent", "t_us": t, "clock": clock,
                    "parent": parent, "rate_hz": None}
        cases = [
            (op("top_disp", "pll_alt"), "SELECT_NOOP"),
            (op("bus_child", "clk26m"), "SELECT_WHILE_FROZEN"),
            (op("top_bus", "pll_alt"), "CRITICAL_PARENT"),
            (op("top_bus", "clk26m"), "GLITCH_CRITICAL_SELECT"),
            (op("clk26m", "pll_main"), "SELECT_ON_SOURCE"),
            (op("top_disp", "pll_main"), "SELECT_PARENT_NOT_OPTION"),
            (op("ghost", "clk26m"), "OP_CLOCK_UNKNOWN"),
        ]
        for bad_op, code in cases:
            b = strip_ops(base()); b["ops"] = [bad_op]
            with self.subTest(code=code):
                self.assertCode(b, code)

    def test_freeze_and_time_rules(self):
        b = strip_ops(base())
        b["ops"] = [{"op": "freeze", "t_us": 1, "clock": "bus_child"}]
        self.assertCode(b, "FREEZE_NOOP")
        b = strip_ops(base())
        b["ops"] = [{"op": "unfreeze", "t_us": 1, "clock": "ao"}]
        self.assertCode(b, "UNFREEZE_NOT_FROZEN")
        b = base(); b["ops"][1]["t_us"] = 5
        self.assertCode(b, "TIME_REGRESSION")

    def test_snapshots_and_anchor(self):
        b = base(); b["initial"]["selections"]["ao"] = "pll_main"
        self.assertCode(b, "SNAPSHOT_MISMATCH")
        b = base(); b["final"]["frozen"]["ao"] = True
        self.assertCode(b, "SNAPSHOT_MISMATCH")
        b = base(); b["expect_head"] = "0" * 64
        self.assertCode(b, "ANCHOR_MISMATCH")
        b = base(); b["expect_head"] = "xyz"
        self.assertCode(b, "ANCHOR_FORMAT")

    def test_non_dict_and_empty_fail_closed(self):
        for bad in (None, [], {}, "false", 0):
            with self.subTest(bad=repr(bad)):
                r = check(bad)
                self.assertEqual(r["verdict"], "FAIL")
                self.assertFalse(r["authorizes"])


if __name__ == "__main__":
    unittest.main()
