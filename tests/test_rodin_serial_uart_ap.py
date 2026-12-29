#!/usr/bin/env python3
"""Mutant tests for scripts/check-rodin-serial-uart-ap.py (lane06).

NAO-FLASHABLE, HW=0: synthetic fixtures only.  Base must pass; every
single-fault mutant must be rejected (fail-closed).
"""

import importlib.util
import unittest
from pathlib import Path

SCRIPT = (Path(__file__).resolve().parents[1]
          / "scripts" / "check-rodin-serial-uart-ap.py")
spec = importlib.util.spec_from_file_location("serial_uart_ap", SCRIPT)
checker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checker)


def uart(i):
    return ("\tuart%d: serial@%x {\n"
            '\t\tcompatible = "mediatek,mt6577-uart";\n'
            "\t\treg = <0 0x%x 0 0x1000>;\n"
            "\t\tinterrupts = <GIC_SPI %d IRQ_TYPE_LEVEL_HIGH>;\n"
            "\t\tclocks = <&clk26m>;\n"
            '\t\tclock-names = "baud";\n'
            "\t\tuart-line = <%d>;\n"
            '\t\tstatus = "disabled";\n\t};\n'
            % (i, 0x11001000 + i * 0x1000, 0x11001000 + i * 0x1000,
               761 + i, i))


SOC = "/ {\n\tsoc {\n" + "".join(uart(i) for i in range(4)) + "\t};\n};\n"
BOARD = ('&uart0 { status = "okay"; };\n'
         + "".join('&uart%d { status = "disabled"; };\n' % i
                   for i in range(1, 4)))
DEFCONFIG = ("CONFIG_SERIAL_8250=y\nCONFIG_SERIAL_8250_CONSOLE=y\n"
             "CONFIG_SERIAL_8250_MT6577=y\nCONFIG_SERIAL_OF_PLATFORM=y\n"
             "CONFIG_SERIAL_8250_NR_UARTS=32\n"
             "CONFIG_SERIAL_8250_RUNTIME_UARTS=0\n"
             "# CONFIG_MTK_UART_APDMA is not set\n")


def run(soc=SOC, board=BOARD, others=None, defconfig=DEFCONFIG):
    return checker.audit(soc, board, others or {}, defconfig)


class SerialUartApTest(unittest.TestCase):
    def test_base_passes(self):
        self.assertEqual(run(), [])

    def test_invented_mt6899_uart_rejected(self):
        self.assertTrue(run(soc=SOC.replace("mt6577-uart", "mt6899-uart", 1)))

    def test_swapped_spi_rejected(self):
        self.assertTrue(run(soc=SOC.replace("GIC_SPI 761", "GIC_SPI 762", 1)))

    def test_reg_size_rejected(self):
        self.assertTrue(run(soc=SOC.replace("0 0x1000", "0 0x2000", 1)))

    def test_bus_clock_rejected(self):
        soc = SOC.replace('clock-names = "baud";',
                          'clock-names = "baud", "bus";', 1)
        self.assertTrue(run(soc=soc))

    def test_dmas_smuggled_rejected(self):
        soc = SOC.replace('status = "disabled";',
                          'dmas = <&apdma 0>;\n\t\tstatus = "disabled";', 1)
        self.assertTrue(run(soc=soc))

    def test_uart_line_swap_rejected(self):
        self.assertTrue(run(soc=SOC.replace("uart-line = <1>;",
                                            "uart-line = <0>;", 1)))

    def test_soc_uart_okay_rejected(self):
        self.assertTrue(run(soc=SOC.replace('status = "disabled";',
                                            'status = "okay";', 1)))

    def test_board_extra_prop_rejected(self):
        board = BOARD.replace('&uart0 { status = "okay"; };',
                              '&uart0 { status = "okay"; clocks = <&x>; };')
        self.assertTrue(run(board=board))

    def test_board_uart1_okay_rejected(self):
        self.assertTrue(run(board=BOARD.replace(
            '&uart1 { status = "disabled"; };',
            '&uart1 { status = "okay"; };')))

    def test_board_uart2_okay_rejected(self):
        self.assertTrue(run(board=BOARD.replace(
            '&uart2 { status = "disabled"; };',
            '&uart2 { status = "okay"; };')))

    def test_board_uart3_okay_rejected(self):
        self.assertTrue(run(board=BOARD.replace(
            '&uart3 { status = "disabled"; };',
            '&uart3 { status = "okay"; };')))

    def test_board_serial_node_smuggle_rejected(self):
        board = BOARD + ('\n/soc { serial@11002000 { compatible = '
                         '"mediatek,mt6577-uart"; status = "okay"; }; };\n')
        self.assertTrue(run(board=board))

    def test_board_uart4_okay_rejected(self):
        self.assertTrue(run(board=BOARD + '\n&uart4 { status = "okay"; };\n'))

    def test_board_path_override_uart1_rejected(self):
        board = BOARD + '\n&{/soc/serial@11002000} { status = "okay"; };\n'
        self.assertTrue(run(board=board))

    def test_soc_path_override_uart1_rejected(self):
        soc = SOC + '\n&{/soc/serial@11002000} { status = "okay"; };\n'
        self.assertTrue(run(soc=soc))

    def test_soc_uart_override_rejected(self):
        self.assertTrue(run(soc=SOC + '\n&uart1 { status = "okay"; };\n'))

    def test_board_uart1_space_okay_rejected(self):
        self.assertTrue(run(board=BOARD + '\n& uart1 { status = "okay"; };\n'))

    def test_soc_uart1_space_okay_rejected(self):
        self.assertTrue(run(soc=SOC + '\n& uart1 { status = "okay"; };\n'))

    def test_other_uart1_space_rejected(self):
        others = {"mt6899-x.dtsi": '& uart1 { status = "okay"; };'}
        self.assertTrue(run(others=others))

    def test_soc_extra_mt6577_node_rejected(self):
        soc = SOC + ('\n/ { foo { compatible = "mediatek,mt6577-uart"; '
                     'status = "okay"; }; };\n')
        self.assertTrue(run(soc=soc))

    def test_board_ns16550a_node_rejected(self):
        board = BOARD + ('\n/ { foo@11002000 { compatible = "ns16550a"; '
                         'status = "okay"; }; };\n')
        self.assertTrue(run(board=board))

    def test_board_dw_apb_uart_node_rejected(self):
        board = BOARD + ('\n/ { foo@11002000 { compatible = '
                         '"snps,dw-apb-uart"; status = "okay"; }; };\n')
        self.assertTrue(run(board=board))

    # Lane10 vigia-1833: overlay fragment / generic UART compatible
    # smuggles, all accepted before S2c.
    OVERLAY = ('\n/ { fragment@0 { target = <&uart1>; '
               '__overlay__ { status = "okay"; }; }; };\n')
    GENERIC = ('\n/ { foo@11002000 { compatible = "snps,dw-apb-uart"; '
               'status = "okay"; }; };\n')
    PL011 = ('\n/ { foo@11002000 { compatible = "arm,pl011"; '
             'status = "okay"; }; };\n')

    def test_board_overlay_uart1_rejected(self):
        self.assertTrue(run(board=BOARD + self.OVERLAY))

    def test_other_overlay_uart1_rejected(self):
        others = {"mt6899-x.dtsi": self.OVERLAY}
        self.assertTrue(run(others=others))

    def test_other_dw_apb_uart_rejected(self):
        others = {"mt6899-x.dtsi": self.GENERIC}
        self.assertTrue(run(others=others))

    def test_soc_dw_apb_uart_rejected(self):
        self.assertTrue(run(soc=SOC + self.GENERIC))

    def test_board_pl011_rejected(self):
        self.assertTrue(run(board=BOARD + self.PL011))

    def test_other_pl011_rejected(self):
        others = {"mt6899-x.dtsi": self.PL011}
        self.assertTrue(run(others=others))

    def test_second_string_uart_compatible_rejected(self):
        board = BOARD + ('\n/ { foo@11002000 { compatible = "x,foo", '
                         '"snps,dw-apb-uart"; status = "okay"; }; };\n')
        self.assertTrue(run(board=board))

    def test_serial_in_other_dtsi_rejected(self):
        others = {"mt6899-x.dtsi": "x: serial@11005000 { }; "}
        self.assertTrue(run(others=others))

    def test_mt6577_module_rejected(self):
        self.assertTrue(run(defconfig=DEFCONFIG.replace(
            "CONFIG_SERIAL_8250_MT6577=y", "CONFIG_SERIAL_8250_MT6577=m")))

    def test_apdma_on_rejected(self):
        self.assertTrue(run(defconfig=DEFCONFIG.replace(
            "# CONFIG_MTK_UART_APDMA is not set", "CONFIG_MTK_UART_APDMA=y")))

    def test_console_missing_rejected(self):
        self.assertTrue(run(defconfig=DEFCONFIG.replace(
            "CONFIG_SERIAL_8250_CONSOLE=y\n", "")))

    def test_duplicate_pin_rejected(self):
        self.assertTrue(run(defconfig=DEFCONFIG + "CONFIG_SERIAL_8250=y\n"))


if __name__ == "__main__":
    unittest.main()
