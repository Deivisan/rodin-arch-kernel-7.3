#!/usr/bin/env python3
"""Lane26: Type-C/TCPM sem PD/CC fake (NAO-FLASHABLE, HW=0)."""
import importlib.util
import pathlib
import subprocess
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
CHECKER = ROOT / "scripts/check-rodin-typec-no-fake-pd.py"
FIX = ROOT / "tests/fixtures"
spec = importlib.util.spec_from_file_location("typec_checker", CHECKER)
chk = importlib.util.module_from_spec(spec)
spec.loader.exec_module(chk)


def run(*paths):
    return subprocess.run([sys.executable, str(CHECKER), *map(str, paths)],
                          capture_output=True, text=True)


class TestTypecNoFakePd(unittest.TestCase):
    def test_fixture_disabled_pass(self):
        r = run(FIX / "rodin-typec-disabled.dts")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_mutante_a_registra_porta_sem_provider(self):
        r = run(FIX / "fail-register-port.c")
        self.assertEqual(r.returncode, 1, r.stdout)

    def test_mutante_b_capability_pd_inventada(self):
        r = run(FIX / "fail-pd-capability.dts")
        self.assertEqual(r.returncode, 1, r.stdout)

    def test_tcpm_role_vbus_falham(self):
        for call in ("tcpm_register_port", "usb_role_switch_set_role",
                     "typec_set_pwr_role", "typec_set_data_role",
                     "typec_set_vconn_role", "tcpm_set_vbus",
                     "tcpm_set_vconn", "usb_role_switch_register"):
            self.assertTrue(chk.check_text("mut.c", f"int p(){{return {call}(x);}}"),
                            call)

    def test_flip_okay_e_supply_falham(self):
        self.assertTrue(chk.check_text("m.dts", 'usb { status = "okay"; };'))
        self.assertTrue(chk.check_text("m.dts", "usb { vbus-supply = <&x>; };"))
        self.assertTrue(chk.check_text("m.dts", "usb { usb-role-switch = <&x>; };"))

    def test_config_provider_ligado_falha(self):
        for cfg in ("CONFIG_TYPEC_TCPM=y", "CONFIG_TYPEC_TCPCI=m",
                    "CONFIG_TYPEC_UCSI=y", "CONFIG_TYPEC_MT6360=m",
                    "CONFIG_TYPEC_DP_ALTMODE=y", "CONFIG_EXTCON_USB_GPIO=y"):
            self.assertTrue(chk.check_text("rodin.config", cfg + "\n"), cfg)

    def test_config_typec_base_e_off_passam(self):
        text = "CONFIG_TYPEC=y\n# CONFIG_TYPEC_TCPM is not set\n"
        self.assertEqual(chk.check_text("rodin.config", text), [])

    def test_comentario_nao_e_codigo(self):
        text = "/* typec_register_port() proibido */\nint p(void){return -19;}\n"
        self.assertEqual(chk.check_text("ok.c", text), [])

    def test_devm_e_mux_switch_nao_evadam(self):
        # Lane6 vigia-2003: prefixo devm_ e mux/switch passavam
        # verdes (\b nao casa apos "_"); connector@ idem.
        for call in ("devm_typec_register_port",
                     "devm_usb_role_switch_register",
                     "typec_register_mux", "typec_register_switch",
                     "typec_mux_set", "typec_switch_set",
                     "typec_set_mode"):
            self.assertTrue(
                chk.check_text("mut.c", f"int p(){{return {call}(x);}}"),
                call)
        self.assertTrue(chk.check_text(
            "m.dts", 'soc { connector@0 { status = "disabled"; }; };'))

    def test_arquivo_ausente_fail_closed(self):
        r = run(ROOT / "nao-existe.dts")
        self.assertEqual(r.returncode, 1, r.stdout)


if __name__ == "__main__":
    unittest.main()
