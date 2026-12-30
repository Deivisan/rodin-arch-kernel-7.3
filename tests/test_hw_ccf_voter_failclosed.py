#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""HW-CCF voter fail-closed: sem voto provado nao habilita clock.

Mutants mutate the real DTSI text in memory; each must be rejected.
HW=0, NAO-FLASHABLE; nothing here credits a hardware cell.
"""
import importlib.util
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location(
    "voter", ROOT / "scripts/check-rodin-hw-ccf-voter.py")
voter = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(voter)

DTS = ROOT / "arch/arm64/boot/dts/mediatek"
VOTER = (DTS / "mt6899-hw-ccf-voter.dtsi").read_text()
CLOCKS = (DTS / "mt6899-clocks.dtsi").read_text()
BOARD = (DTS / "mt6899-rodin.dts").read_text()
# check() is fail-closed without the extra dts/dtsi beside the three
# named files (a flip could hide there); mirror checker main().
_NAMED = {"mt6899-hw-ccf-voter.dtsi", "mt6899-clocks.dtsi",
          "mt6899-rodin.dts"}
EXTRA = {q.name: q.read_text() for pat in ("*.dts", "*.dtsi", "*.dtso")
         for q in sorted(DTS.glob(pat)) if q.name not in _NAMED}


def flip_after(text, label):
    """status disabled -> okay in the first node at/after label."""
    i = text.index(label)
    return text[:i] + text[i:].replace(
        'status = "disabled";', 'status = "okay";', 1)


class HwCcfVoterFailClosed(unittest.TestCase):
    def assertRejected(self, v=VOTER, c=CLOCKS, b=BOARD, extra=EXTRA):
        self.assertTrue(voter.check(v, c, b, extra),
                        "mutant accepted (fail-open)")

    def test_base_real_passa(self):
        self.assertTrue(EXTRA, "no extra dts scanned; scan blind")
        self.assertEqual(voter.check(VOTER, CLOCKS, BOARD, EXTRA), [])

    def test_mutante_hw_ccf_okay(self):
        self.assertRejected(v=flip_after(VOTER, "hw_ccf:"))

    def test_mutante_mm_hw_ccf_okay(self):
        self.assertRejected(v=flip_after(VOTER, "mm_hw_ccf:"))

    def test_mutante_apmixed_sozinho_vota_cego(self):
        # Syscon lookup ignores status: lone consumer flip must fail.
        self.assertRejected(c=flip_after(CLOCKS, "apmixedsys_clk:"))

    def test_mutante_topckgen_sozinho_vota_cego(self):
        self.assertRejected(c=flip_after(CLOCKS, "topckgen_clk:"))

    def test_mutante_mmsys1_sozinho(self):
        self.assertRejected(c=flip_after(CLOCKS, "dispsys1_config_clk:"))

    def test_mutante_status_ausente_eh_habilitado(self):
        i = CLOCKS.index("apmixedsys_clk:")
        c = CLOCKS[:i] + CLOCKS[i:].replace('status = "disabled";', "", 1)
        self.assertRejected(c=c)

    def test_mutante_voter_como_clock_provider(self):
        v = VOTER.replace('status = "disabled";',
                          '#clock-cells = <1>;\n\tstatus = "disabled";', 1)
        self.assertRejected(v=v)

    def test_mutante_clocks_referencia_voter(self):
        c = CLOCKS + '\n&pericfg_ao_clk { clocks = <&hw_ccf 0>; };\n'
        self.assertRejected(c=c)

    def test_mutante_consumidor_extra_sem_prova(self):
        c = CLOCKS.replace("pericfg_ao_clk: clock-controller@11036000 {",
                           "pericfg_ao_clk: clock-controller@11036000 {\n"
                           "\t\t\tmediatek,hardware-voter = <&hw_ccf>;")
        self.assertRejected(c=c)

    def test_mutante_voto_alvo_errado(self):
        c = CLOCKS.replace("mediatek,mm-hw-ccf = <&mm_hw_ccf>;",
                           "mediatek,mm-hw-ccf = <&hw_ccf>;")
        self.assertRejected(c=c)

    def test_mutante_voto_removido(self):
        c = CLOCKS.replace("mediatek,hardware-voter = <&hw_ccf>;", "", 1)
        self.assertRejected(c=c)

    def test_mutante_reg_tamanho_inventado(self):
        self.assertRejected(v=VOTER.replace("0x10320000 0x0 0x2000",
                                            "0x10320000 0x0 0x1000"))

    def test_mutante_compatible_typo(self):
        self.assertRejected(v=VOTER.replace("mediatek,mt6899-hw_ccf",
                                            "mediatek,mt6899-hwccf"))

    def test_mutante_voter_duplicado(self):
        node = re.search(r"hw_ccf: syscon@10320000 \{.*?\};", VOTER, re.S)
        self.assertRejected(v=VOTER + "\n" + node.group(0) + "\n")

    # Duplicate pinned property in the definition: prop() reads
    # the first value, dtc keeps the last -- disabled-then-okay
    # passed every check before this guard (cf. lvts exact).
    def test_mutante_voter_status_duplicado(self):
        v = VOTER.replace('status = "disabled";',
                          'status = "disabled";\n\tstatus = "okay";', 1)
        self.assertRejected(v=v)

    def test_mutante_voter_compatible_duplicado(self):
        v = VOTER.replace(
            'compatible = "mediatek,mt6899-hw_ccf", "syscon";',
            'compatible = "mediatek,mt6899-hw_ccf", "syscon";\n'
            '\tcompatible = "syscon";', 1)
        self.assertRejected(v=v)

    def test_mutante_consumidor_status_duplicado(self):
        i = CLOCKS.index("apmixedsys_clk:")
        c = CLOCKS[:i] + CLOCKS[i:].replace(
            'status = "disabled";',
            'status = "disabled";\n\t\t\tstatus = "okay";', 1)
        self.assertRejected(c=c)

    def test_mutante_mm_hw_ccf_ausente(self):
        v = re.sub(r"mm_hw_ccf: syscon@1163a000 \{.*?\};", "", VOTER, flags=re.S)
        self.assertRejected(v=v)

    # Board &label overrides win over dtsi in the final DT: the old
    # 2-file check passed every mutant below (blind spot, lane06).
    def test_mutante_board_hw_ccf_okay(self):
        self.assertRejected(b=flip_after(BOARD, "&hw_ccf {"))

    def test_mutante_board_mm_hw_ccf_okay(self):
        self.assertRejected(b=flip_after(BOARD, "&mm_hw_ccf {"))

    def test_mutante_board_apmixed_okay_vota_cego(self):
        self.assertRejected(b=flip_after(BOARD, "&apmixedsys_clk {"))

    def test_mutante_board_topckgen_override_removido(self):
        b = BOARD.replace('&topckgen_clk {\n\tstatus = "disabled";\n};\n', "", 1)
        self.assertNotEqual(b, BOARD)
        self.assertRejected(b=b)

    def test_mutante_board_dispsys1_override_duplicado(self):
        self.assertRejected(
            b=BOARD + '\n&dispsys1_config_clk { status = "disabled"; };\n')

    def test_mutante_board_delete_property_status(self):
        b = BOARD.replace('&hw_ccf {\n\tstatus = "disabled";',
                          "&hw_ccf {\n\t/delete-property/ status;", 1)
        self.assertNotEqual(b, BOARD)
        self.assertRejected(b=b)

    def test_mutante_board_prop_extra_no_override(self):
        b = BOARD.replace('&mm_hw_ccf {\n\tstatus = "disabled";',
                          '&mm_hw_ccf {\n\t#clock-cells = <1>;\n'
                          '\tstatus = "disabled";', 1)
        self.assertNotEqual(b, BOARD)
        self.assertRejected(b=b)

    def test_mutante_board_voto_extra(self):
        self.assertRejected(
            b=BOARD + "\n&pericfg_ao_clk {\n"
                      "\tmediatek,hardware-voter = <&hw_ccf>;\n};\n")

    def test_mutante_board_clocks_referencia_voter(self):
        self.assertRejected(
            b=BOARD + "\n&pericfg_ao_clk { clocks = <&mm_hw_ccf 0>; };\n")

    def test_mutante_sem_board(self):
        self.assertTrue(voter.check(VOTER, CLOCKS),
                        "missing board accepted (fail-open)")

    def test_mutante_sem_extra(self):
        self.assertTrue(voter.check(VOTER, CLOCKS, BOARD),
                        "missing extra dts accepted (fail-open)")

    def test_mutante_extra_override_hw_ccf_okay(self):
        extra = dict(EXTRA)
        extra["mt6899-scpsys.dtsi"] += (
            '\n&hw_ccf {\n\tstatus = "okay";\n};\n')
        self.assertRejected(extra=extra)

    # Path-merge / duplicate-window mutants: no label, no voter
    # compatible, no voter property -- DT merges by node path, so
    # these flipped the voter past every label check.
    def test_mutante_board_path_merge_syscon_okay(self):
        self.assertRejected(
            b=BOARD + '\n&soc { syscon@10320000 { status = "okay"; }; };\n')

    def test_mutante_board_root_path_merge_syscon_okay(self):
        self.assertRejected(
            b=BOARD + '\n/ { soc { syscon@1163a000 { status = "okay"; }; }; };\n')

    def test_mutante_extra_path_merge_delete_status(self):
        extra = dict(EXTRA)
        extra["mt6899.dtsi"] += (
            '\n&soc { syscon@1163a000 { /delete-property/ status; }; };\n')
        self.assertRejected(extra=extra)

    def test_mutante_extra_syscon_generico_mesma_janela(self):
        extra = dict(EXTRA)
        extra["mt6899.dtsi"] += (
            '\n&soc { hwccf_alias@10320000 { compatible = "syscon"; '
            'reg = <0x0 0x10320000 0x0 0x2000>; status = "okay"; }; };\n')
        self.assertRejected(extra=extra)

    def test_mutante_clocks_subjanela_do_voter(self):
        self.assertRejected(
            c=CLOCKS + '\n&soc { sub@10321000 { compatible = "syscon"; '
                       'reg = <0x0 0x10321000 0x0 0x1000>; '
                       'status = "okay"; }; };\n')

    def test_mutante_extra_subjanela_reg_1celula_decimal(self):
        extra = dict(EXTRA)
        extra["mt6899.dtsi"] += (
            '\n&soc { sub { compatible = "syscon"; '
            f'reg = <{0x1163A000 + 0x1000} 4096>; status = "okay"; }}; }};\n')
        self.assertRejected(extra=extra)

    def test_mutante_extra_voto_escondido(self):
        extra = dict(EXTRA)
        extra["mt6899-scpsys.dtsi"] += (
            "\n&pericfg_ao_clk {\n"
            "\tmediatek,hardware-voter = <&hw_ccf>;\n};\n")
        self.assertRejected(extra=extra)

    # 3-cell reg (sub-bus 2+1 / 1+2 cells) yielded no 2+2 tuple, so
    # a sub-window syscon there passed unseen; same for a child node
    # nested in the voter (the extra-props check cannot see it).
    def test_mutante_extra_subjanela_reg_3celulas_2mais1(self):
        extra = dict(EXTRA)
        extra["mt6899.dtsi"] += (
            '\n&soc { bus { #address-cells = <2>; #size-cells = <1>; '
            'ranges; sub@10321000 { compatible = "syscon"; '
            'reg = <0x0 0x10321000 0x1000>; status = "okay"; }; }; };\n')
        self.assertRejected(extra=extra)

    def test_mutante_extra_subjanela_reg_3celulas_1mais2(self):
        extra = dict(EXTRA)
        extra["mt6899.dtsi"] += (
            '\n&soc { bus { #address-cells = <1>; #size-cells = <2>; '
            'ranges; sub@1163b000 { compatible = "syscon"; '
            'reg = <0x1163b000 0x0 0x1000>; status = "okay"; }; }; };\n')
        self.assertRejected(extra=extra)

    def test_mutante_filho_dentro_do_voter(self):
        v = VOTER.replace(
            'status = "disabled";',
            'status = "disabled";\n\tvote@0 { compatible = "syscon"; '
            'reg = <0x0 0x0 0x0 0x2000>; status = "okay"; };', 1)
        self.assertNotEqual(v, VOTER)
        self.assertRejected(v=v)

    # &voter fora da allowlist: fragment overlay, syscon generico
    # e alias nao sao voter-prop/clocks=/override, votavam cegos.
    def test_mutante_extra_fragment_overlay_target_hw_ccf(self):
        extra = dict(EXTRA)
        extra["mt6899.dtsi"] += (
            '\nfragment@0 { target = <&hw_ccf>; '
            '__overlay__ { status = "okay"; }; };\n')
        self.assertRejected(extra=extra)

    def test_mutante_board_syscon_generico_mm_hw_ccf(self):
        self.assertRejected(
            b=BOARD + "\n&pericfg_ao_clk { syscon = <&mm_hw_ccf>; };\n")

    def test_mutante_extra_alias_hw_ccf(self):
        extra = dict(EXTRA)
        extra["mt6899.dtsi"] += "\n/ { aliases { hwccf = &hw_ccf; }; };\n"
        self.assertRejected(extra=extra)

    def test_mutante_board_path_merge_consumidor(self):
        # DT merges by path: reopening clock-controller@10000000 by
        # name flips topckgen alone, no label/voter-prop touched.
        self.assertRejected(
            b=BOARD + '\n/ { soc { clock-controller@10000000 { '
                      'status = "okay"; }; }; };\n')

    def test_reg_3celulas_fora_do_voter_passa(self):
        # Legit 2+1 sub-bus reg away from voters/consumers stays
        # legal (0x10000000 is the topckgen window, now pinned).
        extra = dict(EXTRA)
        extra["mt6899.dtsi"] += (
            '\n&soc { bus { #address-cells = <2>; #size-cells = <1>; '
            'ranges; sub@20000000 { compatible = "syscon"; '
            'reg = <0x0 0x20000000 0x1000>; status = "disabled"; }; }; };\n')
        self.assertEqual(voter.check(VOTER, CLOCKS, BOARD, extra), [])


if __name__ == "__main__":
    unittest.main()
