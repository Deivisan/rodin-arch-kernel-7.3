#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Lane30: UFS + suspend pure gates in one host harness (HW=0).

Suspend had no pure header: its refusal logic lived as literals
in mt6899-suspend-rodin.c, pinned only by source-text checkers,
so no host test could execute it and a state value outside the
suspend_state domain was indistinguishable from a real state.
mt6899-suspend-gate.h is now the single decision point (the .c
delegates): .valid rejects every state, known states
(ON/FREEZE/STANDBY/MEM) refuse -EOPNOTSUPP in begin/enter,
out-of-domain values refuse -EINVAL, prepare/probe refuse
-EOPNOTSUPP, and MT6899_SUSPEND_ENABLED=1 breaks the build.

UFS already had that shape (ufs-mt6899-gate.h); it is pinned in
the same binary so a partial flip of either gate fails here:
complete probe context still -ENODEV, reads -ENODEV, every
mutating/unknown/out-of-enum op -EPERM, both locks 0.

Mutants that must fail: suspend valid accepting, begin/enter
succeeding on a known state, domain check dropped (garbage
becomes -EOPNOTSUPP), suspend lock flipped, UFS complete
context succeeding, UFS write lock flipped, UFS read succeeding.
NAO-FLASHABLE, zero UFS writes, no credit. Run via
scripts/ci/run-lane-tests.sh glob test_73_real_*.
"""
import pathlib
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
HEADERS = {
    "mt6899-suspend-gate.h":
        ROOT / "drivers/misc/mediatek/suspend",
    "ufs-mt6899-gate.h": ROOT / "drivers/ufs/host",
}

HARNESS = r"""
#include <errno.h>
#include <limits.h>
#include <stdbool.h>
#include <stdio.h>
#include <string.h>
#include "mt6899-suspend-gate.h"
#include "ufs-mt6899-gate.h"

static int fails;
#define CHECK(cond) do { if (!(cond)) { \
	printf("FAIL %s:%d %s\n", __FILE__, __LINE__, #cond); \
	fails++; } } while (0)

int main(void)
{
	static const int known[] = {
		MT6899_SUSPEND_ON, MT6899_SUSPEND_FREEZE,
		MT6899_SUSPEND_STANDBY, MT6899_SUSPEND_MEM,
	};
	static const int garbage[] = {
		-22, -1, 4, 99, INT_MAX, INT_MIN,
	};
	unsigned int i;

	/* Suspend: lock shut, valid rejects all, known states
	 * unimplemented, garbage is a corrupt description. */
	CHECK(MT6899_SUSPEND_ENABLED == 0);
	CHECK(mt6899_suspend_gate_prepare() == -EOPNOTSUPP);
	CHECK(mt6899_suspend_gate_probe(0) == -EOPNOTSUPP);
	for (i = 0; i < sizeof(known) / sizeof(known[0]); i++) {
		CHECK(mt6899_suspend_gate_valid(known[i]) == 0);
		CHECK(mt6899_suspend_gate_begin(known[i]) ==
		      -EOPNOTSUPP);
		CHECK(mt6899_suspend_gate_enter(known[i]) ==
		      -EOPNOTSUPP);
	}
	for (i = 0; i < sizeof(garbage) / sizeof(garbage[0]); i++) {
		CHECK(mt6899_suspend_gate_valid(garbage[i]) == 0);
		CHECK(mt6899_suspend_gate_begin(garbage[i]) ==
		      -EINVAL);
		CHECK(mt6899_suspend_gate_enter(garbage[i]) ==
		      -EINVAL);
	}

	/* UFS: complete context still locked, no op succeeds. */
	/* Designated: positional init would silently shift when
	 * the exact-value fields were appended to the context. */
	struct ufs_mt6899_probe_ctx complete = {
		.node_available = true, .reg_cells = 4, .irq_cells = 27,
		.has_phys = true, .phy_name_ok = true, .has_clocks = true,
		.has_resets = true, .phy_validated = true,
		.clock_validated = true, .reset_validated = true,
		.supply_validated = true, .reg_addr = 0x112b0000U,
		.reg_size = 0x2a00U,
		.irq_spis = { 707, 716, 717, 718, 719, 720, 721, 722, 723 },
		.clock_names = 13,
	};
	struct ufs_mt6899_probe_ctx empty;

	memset(&empty, 0, sizeof(empty));
	CHECK(UFS_MT6899_WRITE_ENABLED == 0);
	CHECK(UFS_MT6899_DEVICE_ENABLED == 0);
	CHECK(ufs_mt6899_validate_probe_ctx(&complete) == 0);
	CHECK(ufs_mt6899_probe_gate_ctx(&complete) == -ENODEV);
	CHECK(ufs_mt6899_probe_gate_ctx(&empty) == -EINVAL);
	CHECK(ufs_mt6899_probe_gate_ctx(NULL) == -EINVAL);
	CHECK(ufs_mt6899_probe_gate() == -ENODEV);
	CHECK(ufs_mt6899_gate_check(UFS_MT6899_OP_READ) == -ENODEV);
	for (i = UFS_MT6899_OP_WRITE; i <= UFS_MT6899_OP_UNKNOWN;
	     i++)
		CHECK(ufs_mt6899_gate_check(
			(enum ufs_mt6899_op)i) == -EPERM);
	CHECK(ufs_mt6899_gate_check((enum ufs_mt6899_op)-1) ==
	      -EPERM);
	CHECK(ufs_mt6899_gate_check((enum ufs_mt6899_op)99) ==
	      -EPERM);

	printf(fails ? "LANE30 FAIL %d\n" : "LANE30 PASS\n", fails);
	return fails != 0;
}
"""

# (header, anchor, replacement): each must make the harness fail
# to compile or to pass. Anchor missing = test failure, not skip.
MUTANTS = [
    ("suspend-valid-accepts", "mt6899-suspend-gate.h",
     "\t(void)state;\n\treturn 0;", "\t(void)state;\n\treturn 1;"),
    ("suspend-begin-succeeds", "mt6899-suspend-gate.h",
     "mt6899_suspend_gate_begin(int state)\n{\n"
     "\treturn mt6899_suspend_state_known(state) ?\n"
     "\t\t-EOPNOTSUPP : -EINVAL;",
     "mt6899_suspend_gate_begin(int state)\n{\n"
     "\treturn mt6899_suspend_state_known(state) ?\n"
     "\t\t0 : -EINVAL;"),
    ("suspend-domain-dropped", "mt6899-suspend-gate.h",
     "\treturn state >= MT6899_SUSPEND_ON &&\n"
     "\t\tstate <= MT6899_SUSPEND_MEM;",
     "\t(void)state;\n\treturn 1;"),
    ("suspend-lock-flip", "mt6899-suspend-gate.h",
     "#define MT6899_SUSPEND_ENABLED 0",
     "#define MT6899_SUSPEND_ENABLED 1"),
    ("ufs-complete-succeeds", "ufs-mt6899-gate.h",
     "return ufs_mt6899_validate_probe_ctx(ctx) ? "
     "-EINVAL : -ENODEV;",
     "return ufs_mt6899_validate_probe_ctx(ctx) ? "
     "-EINVAL : 0;"),
    ("ufs-write-lock-flip", "ufs-mt6899-gate.h",
     "#define UFS_MT6899_WRITE_ENABLED 0",
     "#define UFS_MT6899_WRITE_ENABLED 1"),
    ("ufs-read-succeeds", "ufs-mt6899-gate.h",
     "\tcase UFS_MT6899_OP_READ:\n\t\treturn -ENODEV;",
     "\tcase UFS_MT6899_OP_READ:\n\t\treturn 0;"),
]


def run_harness(mutant=None):
    with tempfile.TemporaryDirectory() as td:
        td = pathlib.Path(td)
        for name, d in HEADERS.items():
            text = (d / name).read_text()
            if mutant and mutant[1] == name:
                assert mutant[2] in text, \
                    f"mutant anchor missing: {mutant[0]}"
                text = text.replace(mutant[2], mutant[3], 1)
            (td / name).write_text(text)
        (td / "h.c").write_text(HARNESS)
        r = subprocess.run(
            ["cc", "-std=c11", "-Wall", "-Wextra", "-Werror",
             f"-I{td}", str(td / "h.c"), "-o", str(td / "h")],
            capture_output=True, text=True, timeout=30)
        if r.returncode != 0:
            return r
        return subprocess.run([str(td / "h")],
                              capture_output=True, text=True,
                              timeout=30)


class Lane30UfsSuspendGate(unittest.TestCase):
    def test_clean_passes(self):
        r = run_harness()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("LANE30 PASS", r.stdout)

    def test_mutants_rejected(self):
        for mutant in MUTANTS:
            with self.subTest(mutant=mutant[0]):
                r = run_harness(mutant)
                self.assertNotEqual(
                    r.returncode, 0,
                    f"mutant {mutant[0]} accepted: {r.stdout}")


if __name__ == "__main__":
    unittest.main()
