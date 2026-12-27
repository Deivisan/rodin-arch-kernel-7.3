#!/usr/bin/env python3
"""Testes negativos: flip okay / religar config / inventar wake = FAIL."""
import json, pathlib, shutil, subprocess, sys, tempfile, unittest
HERE = pathlib.Path(__file__).resolve().parent
CHECK = HERE / "check_watchdog_suspend.py"
CFG = "path-final/arch/arm64/configs/rodin_defconfig"
DTSI = "path-final/arch/arm64/boot/dts/mediatek/mt6899.dtsi"
RODIN = "path-final/arch/arm64/boot/dts/mediatek/mt6899-rodin.dts"


def run(root):
    return subprocess.run([sys.executable, "-B", str(CHECK),
                           "--root", str(root)],
                          capture_output=True, text=True, timeout=55)


class WatchdogSuspend(unittest.TestCase):
    def mutate(self, rel, old, new, count=1):
        tmp = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, True)
        shutil.copytree(HERE / "path-final", tmp / "path-final")
        shutil.copy(HERE / "contract.json", tmp / "contract.json")
        p = tmp / rel
        t = p.read_text()
        self.assertIn(old, t, rel)
        p.write_text(t.replace(old, new, count))
        return run(tmp)

    def test_pristine_pass(self):
        r = run(HERE)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("PASS", r.stdout)
        self.assertIn("NO_GO", r.stdout)

    def test_audit_rc0(self):
        r = subprocess.run([sys.executable, "-B", str(CHECK), "--audit"],
                           capture_output=True, text=True, timeout=55)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("MEDIATEK_WATCHDOG=y", r.stdout)
        self.assertIn("SUSPEND", r.stdout)

    def test_flip_okay_wdt_dtsi(self):
        r = self.mutate(DTSI, 'watchdog: watchdog@1c00b000 {',
                        'watchdog: watchdog@1c00b000 {\n\t\t\tstatus = "okay";')
        self.assertEqual(r.returncode, 1, r.stdout)

    def test_flip_okay_wdt_board(self):
        r = self.mutate(RODIN, '&watchdog {\n\tstatus = "disabled";',
                        '&watchdog {\n\tstatus = "okay";')
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("DT_OKAY:rodin:watchdog", r.stdout)

    def test_flip_okay_rtc_board(self):
        r = self.mutate(RODIN, '&mt6685_rtc {\n\tstatus = "disabled";',
                        '&mt6685_rtc {\n\tstatus = "okay";')
        self.assertEqual(r.returncode, 1, r.stdout)

    def test_flip_okay_spmi_dtsi(self):
        r = self.mutate(DTSI, 'spmi: spmi@1cc04000 {',
                        'spmi: spmi@1cc04000 {\n\t\t\tstatus = "okay";')
        self.assertEqual(r.returncode, 1, r.stdout)

    def test_remover_disabled_filho_rtc(self):
        r = self.mutate(RODIN, '&ext_32k {\n\tstatus = "disabled";\n};',
                        '&ext_32k {\n};')
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("ext_32k", r.stdout)

    def test_wakeup_source_inventado(self):
        r = self.mutate(RODIN, '&mt6685_rtc {\n\tstatus = "disabled";',
                        '&mt6685_rtc {\n\twakeup-source;\n\tstatus = "disabled";')
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("wakeup-source", r.stdout)

    def test_timeout_sec_inventado(self):
        r = self.mutate(RODIN, '&watchdog {\n\tstatus = "disabled";',
                        '&watchdog {\n\ttimeout-sec = <30>;\n\tstatus = "disabled";')
        self.assertEqual(r.returncode, 1, r.stdout)

    def test_nowayout_inventado(self):
        r = self.mutate(DTSI, 'watchdog: watchdog@1c00b000 {',
                        'watchdog: watchdog@1c00b000 {\n\t\t\tnowayout;')
        self.assertEqual(r.returncode, 1, r.stdout)

    def test_religar_mediatek_watchdog(self):
        r = self.mutate(CFG, "# CONFIG_MEDIATEK_WATCHDOG is not set",
                        "CONFIG_MEDIATEK_WATCHDOG=y")
        self.assertEqual(r.returncode, 1, r.stdout)

    def test_religar_rtc_mt6397(self):
        r = self.mutate(CFG, "# CONFIG_RTC_DRV_MT6397 is not set",
                        "CONFIG_RTC_DRV_MT6397=y")
        self.assertEqual(r.returncode, 1, r.stdout)

    def test_religar_hibernation_autosleep(self):
        for sym in ("HIBERNATION", "PM_USERSPACE_AUTOSLEEP", "SUSPEND"):
            r = self.mutate(CFG, f"# CONFIG_{sym} is not set",
                            f"CONFIG_{sym}=y")
            self.assertEqual(r.returncode, 1, sym + r.stdout)

    def test_apagar_guard_suspend(self):
        # Ausencia != desligado: apagar a linha explicita reprova.
        r = self.mutate(CFG, "# CONFIG_SUSPEND is not set\n", "")
        self.assertEqual(r.returncode, 1, r.stdout)

    def test_baixar_residency_s2idle(self):
        r = self.mutate(DTSI, "min-residency-us = <4294967295>",
                        "min-residency-us = <10000>")
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("S2IDLE", r.stdout)

    def test_drift_config_fora_allowlist(self):
        r = self.mutate(CFG, "CONFIG_NR_CPUS=8", "CONFIG_NR_CPUS=4")
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("DELTA_CFG_FORA_ALLOWLIST", r.stdout)

    def test_contrato_authorizes_e_tipos(self):
        for key, val in (("authorizes_flash", True), ("wdt_armado", "false"),
                         ("prova_hw", True), ("timeout_s", 30),
                         ("rtc_wake", True), ("suspend_provado", True)):
            tmp = pathlib.Path(tempfile.mkdtemp())
            self.addCleanup(shutil.rmtree, tmp, True)
            shutil.copytree(HERE / "path-final", tmp / "path-final")
            c = json.loads((HERE / "contract.json").read_text())
            c[key] = val
            (tmp / "contract.json").write_text(json.dumps(c))
            r = run(tmp)
            self.assertEqual(r.returncode, 1, f"{key}={val!r} {r.stdout}")

    def test_arquivo_ausente_rc2(self):
        tmp = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, True)
        r = run(tmp)
        self.assertEqual(r.returncode, 2, r.stdout)

    def test_uso_invalido_rc2(self):
        r = subprocess.run([sys.executable, "-B", str(CHECK), "--nope"],
                           capture_output=True, text=True, timeout=55)
        self.assertEqual(r.returncode, 2)


    # --- mutantes orch4b-checkers (fail-open cacados) ---

    def test_override_okay_sem_espacos_e_delete(self):
        r = self.mutate(DTSI, "watchdog: watchdog@1c00b000 {",
                        'watchdog: watchdog@1c00b000 {\n'
                        '&watchdog{status="okay";};')
        self.assertEqual(r.returncode, 1, r.stdout)
        r = self.mutate(RODIN, "&watchdog {",
                        "&watchdog { /delete-property/ status; }\n"
                        "&watchdog {")
        self.assertEqual(r.returncode, 1, r.stdout)

    def test_s2idle_residency_board(self):
        r = self.mutate(RODIN, "&uart0 {",
                        "&s2idle { min-residency-us = <0>; };\n"
                        "&uart0 {")
        self.assertEqual(r.returncode, 1, r.stdout)

    def test_cfg_wdt_e_malformada(self):
        r = self.mutate(CFG, "# CONFIG_WATCHDOG is not set",
                        "# CONFIG_WATCHDOG is not set\n"
                        "CONFIG_MTK_WDT=y\nCONFIG_WATCHDOG_CORE=y")
        self.assertEqual(r.returncode, 1, r.stdout)
        r = self.mutate(CFG, "# CONFIG_WATCHDOG is not set",
                        "# CONFIG_WATCHDOG is not set\n"
                        "CONFIG_RTC_DRV_EVIL=y # liga")
        self.assertEqual(r.returncode, 1, r.stdout)

if __name__ == "__main__":
    unittest.main(verbosity=2)
