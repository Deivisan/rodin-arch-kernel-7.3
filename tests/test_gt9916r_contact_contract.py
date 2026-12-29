"""GT9916R contact contract (issue #12): host-compile the real header.

The future report parser must reject, never clamp, an active
contact outside the DT-described super-resolution geometry /
width / pressure ceilings; an all-zero active report is the
measured storm signature, not a touch at the origin.  Inactive
(slot-release) contacts carry no position.  HW=0, no protocol
bytes assumed.
"""
import pathlib
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
HEADER = ROOT / "drivers/input/touchscreen/goodix-gt9916r.h"
DRIVER = ROOT / "drivers/input/touchscreen/goodix-gt9916r.c"
RUNNER = ROOT / "scripts/ci/run-lane-tests.sh"

HARNESS = r"""
#include <stdio.h>
#include "goodix-gt9916r.h"
static int fails;
#define CHECK(name, cond) do { \
	if (!(cond)) { printf("FAIL %s\n", name); fails++; } \
	else printf("PASS %s\n", name); } while (0)
int main(void)
{
	unsigned int lx = 777, ly = 888;
	struct gt9916r_contact origin = {0, 0, 1, 1, true};
	struct gt9916r_contact corner = {GT9916R_PANEL_MAX_X,
		GT9916R_PANEL_MAX_Y, GT9916R_PANEL_MAX_W,
		GT9916R_PANEL_MAX_P, true};
	struct gt9916r_contact c;

	CHECK("origin-active-valid", gt9916r_contact_valid(&origin));
	CHECK("corner-logical", gt9916r_contact_logical(&corner, &lx, &ly)
		&& lx == 1219 && ly == 2711);
	c = corner; c.x++;
	CHECK("x-overflow-rejected", !gt9916r_contact_valid(&c));
	c = corner; c.y++;
	CHECK("y-overflow-rejected", !gt9916r_contact_valid(&c));
	c = corner; c.w++;
	CHECK("w-overflow-rejected", !gt9916r_contact_valid(&c));
	c = corner; c.p++;
	CHECK("p-overflow-rejected", !gt9916r_contact_valid(&c));
	c = (struct gt9916r_contact){0, 0, 0, 0, true};
	CHECK("all-zero-active-rejected", !gt9916r_contact_valid(&c));
	c.active = false; c.x = 999999; c.y = 999999;
	CHECK("inactive-ignored", gt9916r_contact_valid(&c));
	lx = 777; ly = 888;
	CHECK("inactive-no-logical",
		!gt9916r_contact_logical(&c, &lx, &ly)
		&& lx == 777 && ly == 888);
	CHECK("null-rejected", !gt9916r_contact_valid(NULL)
		&& !gt9916r_contact_logical(NULL, &lx, &ly)
		&& !gt9916r_contact_logical(&corner, NULL, &ly)
		&& !gt9916r_contact_logical(&corner, &lx, NULL));
	printf("fails=%d\n", fails);
	return fails != 0;
}
"""


class Gt9916rContactContractTest(unittest.TestCase):
    def test_host_harness(self):
        with tempfile.TemporaryDirectory() as td:
            src = pathlib.Path(td) / "harness.c"
            exe = pathlib.Path(td) / "harness"
            src.write_text(HARNESS)
            subprocess.run(
                ["cc", "-std=c11", "-Wall", "-Wextra", "-Werror",
                 "-I", str(HEADER.parent), str(src), "-o", str(exe)],
                check=True, capture_output=True, text=True, timeout=60)
            out = subprocess.run([str(exe)], check=True,
                                 capture_output=True, text=True,
                                 timeout=30).stdout
        self.assertIn("fails=0", out)
        self.assertEqual(out.count("PASS "), 10, out)

    def test_wired_and_plugged(self):
        # Driver validates the contract; test runs in CI shards.
        self.assertIn("gt9916r_contact_logical", DRIVER.read_text())
        self.assertIn("tests/test_gt9916r_contact_contract.py",
                      RUNNER.read_text())
        # Still fail-closed: no input device, no IRQ, no SPI I/O.
        driver = DRIVER.read_text()
        for banned in ("input_register_device", "request_irq",
                       "spi_write", "spi_read", "spi_sync"):
            self.assertNotIn(banned, driver)


if __name__ == "__main__":
    unittest.main()
