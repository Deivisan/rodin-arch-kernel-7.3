#!/usr/bin/env python3
"""Mutant tests for scripts/check-rodin-aliases-chosen.py (lane08).

NAO-FLASHABLE, HW=0: synthetic source fixtures only, no hardware.
Each mutant is the known-good fixture with exactly one incoherence;
the checker must reject every one (fail-closed) and accept the base.
"""

import importlib.util
import unittest
from pathlib import Path

SCRIPT = (Path(__file__).resolve().parents[1]
          / "scripts" / "check-rodin-aliases-chosen.py")
spec = importlib.util.spec_from_file_location("aliases_chosen", SCRIPT)
checker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checker)

SOC = """
/ {
	aliases {
		serial0 = &uart0;
		serial1 = &uart1;
		serial2 = &uart2;
		serial3 = &uart3;
	};
	soc {
		uart0: serial@11001000 { status = "disabled"; };
		uart1: serial@11002000 { status = "disabled"; };
		uart2: serial@11003000 { status = "disabled"; };
		uart3: serial@11004000 { status = "disabled"; };
	};
};
"""

BOARD = """
/ {
	chosen {
		bootargs = "earlycon=mtk8250,mmio32,0x11001000 console=ttyS0,921600n8";
		stdout-path = "serial0:921600n8";
	};
};
&uart0 { status = "okay"; };
&uart1 { status = "disabled"; };
&uart2 { status = "disabled"; };
&uart3 { status = "disabled"; };
"""

DEFCONFIG = 'CONFIG_CMDLINE="bootconfig ioremap_guard"\n'


def run(soc=SOC, board=BOARD, others=None, defconfig=DEFCONFIG):
    return checker.audit(soc, board, others or {}, defconfig)


class AliasesChosenTest(unittest.TestCase):
    def test_base_passes(self):
        self.assertEqual(run(), [])

    def test_soc_chosen_rejected(self):
        soc = SOC.replace("soc {", 'chosen { stdout-path = "serial0"; };\n\tsoc {')
        self.assertTrue(any("SoC layer defines chosen" in b for b in run(soc=soc)))

    def test_alias_to_undefined_label_rejected(self):
        self.assertTrue(run(soc=SOC.replace("&uart3", "&uart9")))

    def test_extra_alias_rejected(self):
        soc = SOC.replace("serial3 = &uart3;",
                          "serial3 = &uart3;\n\t\tmmc0 = &uart0;")
        self.assertTrue(run(soc=soc))

    def test_serial0_target_disabled_rejected(self):
        board = BOARD.replace('&uart0 { status = "okay"; };',
                              '&uart0 { status = "disabled"; };')
        self.assertTrue(any("uart0 final status" in b for b in run(board=board)))

    def test_serial1_target_enabled_rejected(self):
        board = BOARD.replace('&uart1 { status = "disabled"; };',
                              '&uart1 { status = "okay"; };')
        self.assertTrue(run(board=board))

    def test_permissive_bootargs_rejected(self):
        board = BOARD.replace("console=ttyS0,921600n8",
                              "console=ttyS0,921600n8 androidboot.selinux=permissive")
        self.assertTrue(any("insecure" in b for b in run(board=board)))

    def test_enforcing0_bootargs_rejected(self):
        board = BOARD.replace("console=ttyS0,921600n8",
                              "console=ttyS0,921600n8 enforcing=0")
        self.assertTrue(run(board=board))

    def test_duplicate_console_rejected(self):
        board = BOARD.replace("console=ttyS0,921600n8",
                              "console=ttyS0,921600n8 console=ttyS1,921600n8")
        self.assertTrue(any("duplicate boot key" in b for b in run(board=board)))

    def test_wrong_stdout_rejected(self):
        board = BOARD.replace("serial0:921600n8", "serial1:921600n8")
        self.assertTrue(run(board=board))

    def test_missing_chosen_rejected(self):
        board = BOARD.replace("chosen {", "notchosen {")
        self.assertTrue(run(board=board))

    def test_chosen_in_other_dtsi_rejected(self):
        others = {"mt6899-usb.dtsi": '/ { chosen { bootargs = "x"; }; };'}
        self.assertTrue(run(others=others))

    def test_duplicate_stdout_path_rejected(self):
        # prop_string reads the first; dtc keeps the last (serial1).
        board = BOARD.replace(
            'stdout-path = "serial0:921600n8";',
            'stdout-path = "serial0:921600n8";\n'
            '\t\tstdout-path = "serial1:921600n8";')
        self.assertTrue(any("chosen body" in b for b in run(board=board)))

    def test_chosen_extra_props_rejected(self):
        for extra in ("kaslr-seed = <0xdeadbeef 0x12345678>;",
                      "rng-seed = [01 02 03 04];",
                      "linux,initrd-start = <0 0x50000000>;",
                      "linux,initrd-end = <0 0x51000000>;",
                      'x { status = "okay"; };'):
            board = BOARD.replace("stdout-path",
                                  extra + "\n\t\tstdout-path")
            self.assertTrue(run(board=board), extra)

    def test_aliases_extra_statement_rejected(self):
        soc = SOC.replace("serial3 = &uart3;",
                          "serial3 = &uart3;\n\t\tfoo = <1>;")
        self.assertTrue(any("aliases body" in b for b in run(soc=soc)))

    def test_defconfig_insecure_cmdline_rejected(self):
        self.assertTrue(run(defconfig='CONFIG_CMDLINE="permissive"\n'))

    def test_defconfig_force_rejected(self):
        self.assertTrue(run(defconfig=DEFCONFIG + "CONFIG_CMDLINE_FORCE=y\n"))


if __name__ == "__main__":
    unittest.main()
