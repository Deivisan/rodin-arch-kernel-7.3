#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""DRAM memory node: positivo na arvore real + mutantes do furo.

Furo (main 39a3205): pin do placeholder era substring sem strip de
comentario nem contagem de nos em check-rodin-memory-failclosed.py;
segundo banco memory@, reg trocado com substring em comentario, no
em .dtsi e usable-memory-range passavam. Nome test_73_real_* entra
no glob de scripts/ci/run-lane-tests.sh (gate nos 2 shards).
NAO-FLASHABLE, HW=0/190.
"""
import importlib.util
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "dram", ROOT / "scripts/check-rodin-dram-memory-node.py")
dram = importlib.util.module_from_spec(spec)
spec.loader.exec_module(dram)

BOARD = """\
/ {
\tmemory@40000000 {
\t\tdevice_type = "memory";
\t\treg = <0 0x40000000 0 0x40000000>;
\t};
\treserved-memory {
\t\t#address-cells = <2>;
\t\tmkp_mem: mkp-kernel-code-protection-memory {
\t\t\tstatus = "disabled";
\t\t};
\t};
};
"""


def files(board=BOARD, extra=None):
    f = {"mt6899-rodin.dts": board, "mt6899.dtsi": "/ { };\n"}
    if extra:
        f.update(extra)
    return f


class DramMemoryNode(unittest.TestCase):
    def test_real_ok(self):
        d = ROOT / "arch/arm64/boot/dts/mediatek"
        real = {p.name: p.read_text() for p in sorted(d.iterdir())
                if p.suffix in (".dts", ".dtsi")}
        self.assertEqual(dram.check(real), [])

    def test_replica_ok(self):  # reserved-memory nao e o no memory
        self.assertEqual(dram.check(files()), [])

    def test_segundo_banco_falha(self):
        mut = BOARD.replace("\treserved-memory {",
                            "\tmemory@80000000 {\n"
                            "\t\tdevice_type = \"memory\";\n"
                            "\t\treg = <0 0x80000000 2 0x0>;\n"
                            "\t};\n\treserved-memory {")
        self.assertNotEqual(mut, BOARD)
        self.assertTrue(dram.check(files(mut)))

    def test_reg_trocado_substring_em_comentario_falha(self):
        mut = BOARD.replace(
            "reg = <0 0x40000000 0 0x40000000>;",
            "reg = <0 0x40000000 3 0x0>;\n"
            "\t\t/* reg = <0 0x40000000 0 0x40000000>; */")
        self.assertNotEqual(mut, BOARD)
        self.assertTrue(dram.check(files(mut)))

    def test_no_em_dtsi_falha(self):
        self.assertTrue(dram.check(files(extra={
            "mt6899.dtsi": "/ { memory@40000000 { "
                           "device_type = \"memory\"; "
                           "reg = <0 0x40000000 0 0x40000000>; "
                           "}; };\n"})))

    def test_sem_device_type_falha(self):
        mut = BOARD.replace('\t\tdevice_type = "memory";\n', "")
        self.assertTrue(dram.check(files(mut)))

    def test_reg_duas_tuplas_falha(self):
        mut = BOARD.replace("reg = <0 0x40000000 0 0x40000000>;",
                            "reg = <0 0x40000000 0 0x40000000 "
                            "0 0x80000000 0 0x40000000>;")
        self.assertTrue(dram.check(files(mut)))

    def test_usable_memory_range_falha(self):
        mut = BOARD.replace("\treserved-memory {",
                            "\tchosen { linux,usable-memory-range = "
                            "<0 0x40000000 0 0x80000000>; };\n"
                            "\treserved-memory {")
        self.assertTrue(dram.check(files(mut)))

    def test_label_falha(self):
        mut = BOARD.replace("memory@40000000 {",
                            "dram: memory@40000000 {")
        self.assertTrue(dram.check(files(mut)))


if __name__ == "__main__":
    unittest.main()
