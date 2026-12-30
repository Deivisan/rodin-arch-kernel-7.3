#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Mutantes fail-closed: exact-pins watchdog/RTC rodin 7.3 (lane8).

NAO-FLASHABLE, HW=0. O checker nao tinha teste proprio; cada
mutante abaixo sobrevivia a ele (e, salvo nota, tambem ao
check-rodin-watchdog-rtc-suspend.py) antes desta lane.
Rodar: python3 -m unittest tests.test_rodin_watchdog_rtc_exact_pins
"""
import importlib.util
import pathlib
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "check_wdt_exact",
    ROOT / "scripts/check-rodin-watchdog-rtc-exact-pins.py")
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)

DTSI = """
/ { soc {
\twatchdog: watchdog@1c00b000 {
\t\tcompatible = "mediatek,mt6899-wdt", "mediatek,mt6589-wdt",
\t\t\t     "syscon", "simple-mfd";
\t\treg = <0 0x1c00b000 0 0x100>;
\t\tstatus = "disabled";
\t};
\tmt6685_rtc: rtc {
\t\tcompatible = "mediatek,mt6685-rtc";
\t\tinterrupt-parent = <&mt6685_mfd>;
\t\tinterrupts = <0x9 0>;
\t\tinterrupt-names = "rtc";
\t\tbase = <0x580>;
\t\t#address-cells = <1>;
\t\t#size-cells = <1>;
\t\tstatus = "disabled";
\t\tfg_init: fg-init@0 {
\t\t\treg = <0 0x1>;
\t\t\tstatus = "disabled";
\t\t};
\t\tfg_soc: fg-soc@1 {
\t\t\treg = <1 0x1>;
\t\t\tstatus = "disabled";
\t\t};
\t\text_32k: ext-32k@2 {
\t\t\treg = <2 0x1>;
\t\t\tbits = <6 1>;
\t\t\tstatus = "disabled";
\t\t};
\t};
}; };
"""


class WatchdogRtcExactPins(unittest.TestCase):
    def mutate(self, old, new):
        self.assertEqual(DTSI.count(old), 1, old)
        return DTSI.replace(old, new)

    def assertFails(self, text, needle):
        errors = mod.check_text(text)
        self.assertTrue(any(needle in e for e in errors),
                        f"esperava FAIL com {needle!r}, veio {errors}")

    def test_fixture_e_dtsi_real_passam(self):
        self.assertEqual(mod.check_text(DTSI), [])
        real = (ROOT / mod.DTSI).read_text()
        self.assertEqual(mod.check_text(real), [])

    def test_reg_segundo_grupo_celulas_falha(self):
        self.assertFails(self.mutate(
            "reg = <0 0x1c00b000 0 0x100>;",
            "reg = <0 0x1c00b000 0 0x100>, <0 0x10007000 0 0x1000>;"),
            "reg")

    def test_reg_duplicado_largo_antes_do_pin_falha(self):
        self.assertFails(self.mutate(
            "reg = <0 0x1c00b000 0 0x100>;",
            "reg = <0 0x0 0 0xffffffff>;\n"
            "\t\treg = <0 0x1c00b000 0 0x100>;"), "duplicada")

    def test_status_duplicado_okay_antes_falha(self):
        # O suspend ja matava este (redefinicao); o exact era cego.
        self.assertFails(self.mutate(
            '\t\tstatus = "disabled";\n\t};\n\tmt6685_rtc',
            '\t\tstatus = "okay";\n\t\tstatus = "disabled";\n'
            '\t};\n\tmt6685_rtc'), "duplicada")

    def test_compatible_string_mais_celula_falha(self):
        self.assertFails(self.mutate(
            '"syscon", "simple-mfd";',
            '"syscon", "simple-mfd", <0x1234>;'), "compatible")

    def test_interrupts_segundo_grupo_falha(self):
        self.assertFails(self.mutate(
            "interrupts = <0x9 0>;",
            "interrupts = <0x9 0>, <0xa 0>;"), "interrupts")

    def test_interrupt_parent_segundo_grupo_falha(self):
        self.assertFails(self.mutate(
            "interrupt-parent = <&mt6685_mfd>;",
            "interrupt-parent = <&mt6685_mfd>, <&gic>;"),
            "interrupt-parent")

    def test_base_segundo_grupo_falha(self):
        self.assertFails(self.mutate(
            "base = <0x580>;", "base = <0x580>, <0x999>;"), "base")

    def test_status_okay_apos_filhos_do_rtc_falha(self):
        # So o head antes do 1o filho era parseado.
        self.assertFails(self.mutate(
            "\t\t};\n\t};\n}; };",
            "\t\t};\n\t\tstatus = \"okay\";\n\t};\n}; };"),
            "status")

    def test_filho_extra_sem_unit_address_falha(self):
        # Lane RTC 2254: kids so enumerava filhos com @N; filho
        # extra sem @ (com/sem rotulo) escapava do exact-pin.
        self.assertFails(self.mutate(
            "\t\t};\n\t};\n}; };",
            '\t\t};\n\t\textra { status = "okay"; };\n\t};\n}; };'),
            "filhos")
        self.assertFails(self.mutate(
            "\t\t};\n\t};\n}; };",
            '\t\t};\n\t\textra_lbl: extra { status = "okay"; };'
            "\n\t};\n}; };"), "filhos")

    def test_filho_aninhado_sem_unit_address_falha(self):
        # own_props_text ignora o interior dos filhos pinados.
        self.assertFails(self.mutate(
            "\t\t\tbits = <6 1>;",
            '\t\t\tbits = <6 1>;\n\t\t\tfilho { status = "okay"; };'),
            "filho aninhado")
        self.assertFails(self.mutate(
            "\t\t\treg = <0 0x1>;",
            '\t\t\treg = <0 0x1>;\n\t\t\tfilho { status = "okay"; };'),
            "filho aninhado")

    def test_rotulo_de_filho_trocado_falha(self):
        # So nome@N era pinado; o rotulo (alvo de override) nao.
        self.assertFails(self.mutate(
            "fg_init: fg-init@0", "outro: fg-init@0"), "filhos")

    def test_override_watchdog_exato_passa_e_drift_falha(self):
        # Lane watchdog-aux: &watchdog so tinha pin no RTC; reg
        # alargado/compatible trocado/filho reboot-mode com status
        # disabled fundiam na arvore efetiva (PASS antes da lane).
        ok = DTSI + '&watchdog { status = "disabled"; };\n'
        self.assertEqual(mod.check_text(ok), [])
        self.assertFails(DTSI + "&watchdog {\n"
                         "\treg = <0 0x1c00b000 0 0x1000>;\n"
                         '\tstatus = "disabled"; };\n', "watchdog")
        self.assertFails(DTSI + '&watchdog { status = "disabled"; '
                         'reboot-mode { compatible = '
                         '"mediatek,mt6589-reboot-mode"; }; };\n',
                         "filho aninhado")
        self.assertFails(DTSI + "&{/soc/watchdog@1c00b000} "
                         '{ clocks = <&x>; status = "disabled"; };\n',
                         "watchdog-path")

    def test_segunda_definicao_watchdog_falha(self):
        self.assertFails(DTSI + "/ { soc { watchdog@1c00b000 { "
                         'status = "disabled"; }; }; };\n',
                         "definicoes watchdog@")

    def test_redefinicao_watchdog_em_fragmento_falha(self):
        # Root-mode: fragmento/board redefinindo watchdog@ por path
        # escapava (so override RTC era varrido fora do .dtsi).
        with tempfile.TemporaryDirectory() as td:
            dts = pathlib.Path(td) / pathlib.Path(mod.DTSI).parent
            dts.mkdir(parents=True)
            (dts / "mt6899.dtsi").write_text(DTSI)
            (dts / "frag.dtsi").write_text(
                "/ { soc { watchdog@1c00b000 { "
                "reg = <0 0x1c00b000 0 0x1000>; "
                'status = "disabled"; }; }; };\n')
            self.assertEqual(mod.main(["--root", td]), 1)
            (dts / "frag.dtsi").write_text(
                '&watchdog { status = "disabled"; };\n')
            self.assertEqual(mod.main(["--root", td]), 0)

    def test_reg_expressao_falha_sem_traceback(self):
        self.assertFails(self.mutate(
            "reg = <0 0x1c00b000 0 0x100>;",
            "reg = <0 (0x1c00b000) 0 0x100>;"), "invalido")


if __name__ == "__main__":
    unittest.main()
