#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Negativos fail-closed: override de label cpufreq-hw/LVTS (onda23).

NAO-FLASHABLE, HW=0. ARM_MEDIATEK_CPUFREQ_HW=m ja esta no
defconfig: um &performance { status = "okay"; } solto no DTS da
placa probava o cpufreq-hw com zero OPP (vendor nao tem tabela
operating-points de CPU), zero cooler provado e zero medicao HW,
enquanto o fragmento seguia disabled e o checker passava.
Toda mutacao aqui e um bypass que NAO pode passar; arvore
intacta exige PASS. Nenhum operating-points inventado.
"""
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

BASE = pathlib.Path(os.environ.get(
    "RODIN_BASE", pathlib.Path(__file__).resolve().parent.parent))
DTS = "arch/arm64/boot/dts/mediatek"
BOARD = f"{DTS}/mt6899-rodin.dts"
FRAG = "arch/arm64/configs/rodin-73-cpufreq-cooling.config"
DEF = "arch/arm64/configs/rodin_defconfig"
GUARDED = ["performance", "cpuhvfs", "fdvfs", "cpu_mcucfg",
           "cpu_pll", "csram_sys", "curve_adj", "lvts"]


class CpufreqOverrideGate(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="cpufreq-ovr-"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        shutil.copytree(BASE / DTS, self.tmp / DTS)
        for rel in ("drivers/cpufreq/mediatek-cpufreq-hw.c",
                    "scripts/check-rodin-cpufreq-cooling.py", FRAG, DEF):
            dst = self.tmp / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(BASE / rel, dst)

    def run_checker(self):
        return subprocess.run(
            [sys.executable,
             str(self.tmp / "scripts/check-rodin-cpufreq-cooling.py"),
             str(self.tmp), "--fragment", str(self.tmp / FRAG),
             "--defconfig", str(self.tmp / DEF)],
            capture_output=True, text=True, timeout=60)

    def mutate(self, rel, old, new):
        p = self.tmp / rel
        t = p.read_text()
        self.assertIn(old, t, f"ancora sumiu em {rel}: {old[:50]}")
        p.write_text(t.replace(old, new, 1))

    def append(self, rel, text):
        with open(self.tmp / rel, "a") as f:
            f.write(text)

    def assert_fails(self, needle):
        r = self.run_checker()
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn(needle, r.stderr)

    def test_intact_passes(self):
        r = self.run_checker()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("PASS: cpufreq-cooling", r.stdout)

    def test_board_okay_override_each_guarded(self):
        for label in GUARDED:
            with self.subTest(label=label):
                self.append(BOARD, f'\n&{label} {{\n\tstatus = "okay";\n}};\n')
                self.assert_fails(f"&{label} override is not exactly")
                # desfaz p/ proximo subTest partir da arvore intacta
                p = self.tmp / BOARD
                p.write_text(p.read_text().rsplit(f"\n&{label} {{", 1)[0]
                             + "\n")

    def test_board_status_ok_short_form(self):
        # status="ok" tambem habilita no DT; nao e re-disable.
        self.append(BOARD, '\n&performance {\n\tstatus = "ok";\n};\n')
        self.assert_fails("&performance override is not exactly")

    def test_delete_property_status_reenables(self):
        self.append(BOARD,
                    "\n&lvts {\n\t/delete-property/ status;\n};\n")
        self.assert_fails("&lvts override is not exactly")

    def test_extra_property_smuggled_in_redisable(self):
        self.mutate(BOARD, '&fdvfs {\n\tstatus = "disabled";\n};',
                    '&fdvfs {\n\tstatus = "disabled";\n'
                    '\tcooling-device = <&lvts 0 1>;\n};')
        self.assert_fails("&fdvfs override is not exactly")

    def test_redisable_removed_from_board(self):
        self.mutate(BOARD, '&performance {\n\tstatus = "disabled";\n};\n',
                    "")
        self.assert_fails("redundant re-disable set drift")

    def test_redisable_duplicated_on_board(self):
        self.append(BOARD,
                    '\n&performance {\n\tstatus = "disabled";\n};\n')
        self.assert_fails("redundant re-disable set drift")

    def test_override_in_other_dtsi(self):
        self.append(f"{DTS}/mt6899-sensors.dtsi",
                    '\n&cpuhvfs {\n\tstatus = "okay";\n};\n')
        self.assert_fails("&cpuhvfs override is not exactly")

    def test_override_in_overlay_dtso(self):
        (self.tmp / DTS / "evil.dtso").write_text(
            '&performance {\n\tstatus = "okay";\n};\n')
        self.assert_fails("&performance override is not exactly")

    def test_path_phandle_status_override(self):
        self.append(
            BOARD,
            '\n&{/soc/performance-controller@c0dd360} {\n'
            '\tstatus = "okay";\n};\n')
        self.assert_fails("path-phandle override carrying status")

    def test_invented_opp_still_fails(self):
        # Contrato original intacto: zero operating-points inventado.
        self.append(f"{DTS}/mt6899-opp-cpufreq.dtsi",
                    "\n/ { opp { operating-points-v2 = <&x>; }; };\n")
        self.assert_fails("operating-points table")


if __name__ == "__main__":
    unittest.main()
