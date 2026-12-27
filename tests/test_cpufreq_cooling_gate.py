#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Negativos fail-closed: cpufreq-hw cooling gate (rodin 7.3).

NAO-FLASHABLE, HW=0. Monta arvore minima em tmp a partir da base
(RODIN_BASE ou raiz do repo), aplica mutacao e exige FAIL do
checker; arvore intacta exige PASS. Nenhum cooler/OPP inventado:
toda mutacao e um bypass que NAO pode passar.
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
FRAG = "arch/arm64/configs/rodin-73-cpufreq-cooling.config"
DEF = "arch/arm64/configs/rodin_defconfig"


class CoolingGate(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="cooling-gate-"))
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

    def test_cooling_cells_unlabeled_cpu(self):
        self.append(f"{DTS}/mt6899.dtsi",
                    "\n/ { cpus { cpu@0 { #cooling-cells = <2>; }; }; };\n")
        self.assert_fails("#cooling-cells advertised")

    def test_cooling_cells_with_map_same_file(self):
        # Bypass antigo: map no mesmo arquivo desligava a checagem.
        self.append(f"{DTS}/mt6899.dtsi",
                    "\n/ { x { #cooling-cells = <2>; cooling-maps {"
                    " m { cooling-device = <&lvts 0 1>; }; }; }; };\n")
        self.assert_fails("#cooling-cells advertised")

    def test_cooling_device_path_phandle(self):
        self.append(f"{DTS}/mt6899.dtsi",
                    "\n/ { thermal-zones { z { cooling-maps { m {"
                    " cooling-device = <&{/cpus/cpu@0} 0 1>; }; }; }; }; };\n")
        self.assert_fails("path phandle")

    def test_overlay_dtso_scanned(self):
        (self.tmp / DTS / "evil.dtso").write_text(
            "/ { opp { opp-hz = <2000000000>; }; };\n")
        self.assert_fails("opp-hz")

    def test_string_comment_hides_opp(self):
        # Bypass antigo: "//" dentro de string comia o resto da linha.
        self.append(f"{DTS}/mt6899-opp-cpufreq.dtsi",
                    '\n/ { x { label = "a //"; opp-hz = <1>; }; };\n')
        self.assert_fails("opp-hz")

    def test_config_trailing_space(self):
        self.append(FRAG, "CONFIG_CPU_THERMAL=y \n")
        self.assert_fails("malformed config line")

    def test_config_inline_comment(self):
        self.append(FRAG, "CONFIG_CPU_THERMAL=y # liga\n")
        self.assert_fails("malformed config line")

    def test_fair_share_and_lvts_skeleton_on(self):
        self.mutate(FRAG, "# CONFIG_THERMAL_GOV_FAIR_SHARE is not set",
                    "CONFIG_THERMAL_GOV_FAIR_SHARE=y")
        self.assert_fails("CONFIG_THERMAL_GOV_FAIR_SHARE=y")

    def test_lvts_upstream_module_still_fails(self):
        # MTK_LVTS_THERMAL e de outros SoCs (sem match mt6899) e o
        # no esta disabled/sem calibracao: =m nao pode ser exigido
        # nem aceito; sensor que alimenta trip critical sem prova.
        self.mutate(FRAG, "# CONFIG_MTK_LVTS_THERMAL is not set",
                    "CONFIG_MTK_LVTS_THERMAL=m")
        self.assert_fails("CONFIG_MTK_LVTS_THERMAL=m must be off")

    def test_lvts_skeleton_module_still_fails(self):
        self.mutate(FRAG, "# CONFIG_MTK_MT6899_LVTS_THERMAL is not set",
                    "CONFIG_MTK_MT6899_LVTS_THERMAL=m")
        self.assert_fails("CONFIG_MTK_MT6899_LVTS_THERMAL=m must be off")

    def test_driver_gate_removed(self):
        self.mutate("drivers/cpufreq/mediatek-cpufreq-hw.c",
                    "\t.no_cooling_dev = true,\n", "")
        self.assert_fails("mt6899 variant lacks .no_cooling_dev")

    def test_driver_gate_on_wrong_variant(self):
        # Gate no variant base nao protege o MT6899.
        self.mutate("drivers/cpufreq/mediatek-cpufreq-hw.c",
                    "\t.no_cooling_dev = true,\n", "")
        self.mutate("drivers/cpufreq/mediatek-cpufreq-hw.c",
                    "cpufreq_mtk_base_variant = {\n",
                    "cpufreq_mtk_base_variant = {\n\t.no_cooling_dev = true,\n")
        self.assert_fails("mt6899 variant lacks .no_cooling_dev")

    def test_driver_flag_clear_removed(self):
        self.mutate("drivers/cpufreq/mediatek-cpufreq-hw.c",
                    "cpufreq_mtk_hw_driver.flags &= ~CPUFREQ_IS_COOLING_DEV;",
                    "/* gate removido */")
        self.assert_fails("MT6899 gate missing")

    def test_cpu_thermal_module_still_fails(self):
        self.mutate(FRAG, "# CONFIG_CPU_THERMAL is not set",
                    "CONFIG_CPU_THERMAL=m")
        self.assert_fails("CONFIG_CPU_THERMAL=m must be off")


    def test_board_reopens_zone_by_path(self):
        # Zonas nao tem label: reabrir por path no board DTS faz
        # merge sobre o disabled do SoC e passava nos 3 checkers
        # termicos (so leem mt6899.dtsi / overrides de label).
        self.append(f"{DTS}/mt6899-rodin.dts",
                    "\n/ { thermal-zones { soc-max {"
                    " status = \"okay\"; polling-delay = <1000>;"
                    " thermal-governor = \"step_wise\"; }; }; };\n")
        self.assert_fails("thermal-zones re-opened outside")

    def test_board_delete_property_zone_status(self):
        self.append(f"{DTS}/mt6899-rodin.dts",
                    "\n/ { thermal-zones { soc-max {"
                    " /delete-property/ status; }; }; };\n")
        self.assert_fails("thermal-zones re-opened outside")

    def test_trip_redefinido_hex_hysteresis_negativa(self):
        # Merge DT: redefinir soc-max-trip com temperature hex
        # (50000 mC, fora de ordem vs passive 119000) e hysteresis
        # negativa passava: regex decimal so contava <119000>/<2000>
        # canonicos, 29/29 intactos nos 3 checkers termicos.
        self.mutate(f"{DTS}/mt6899.dtsi",
                    "\t\t\t\t\ttype = \"critical\";\n"
                    "\t\t\t\t};\n\t\t\t};\n\t\t};\n",
                    "\t\t\t\t\ttype = \"critical\";\n"
                    "\t\t\t\t};\n\t\t\t};\n"
                    "\t\t\ttrips {\n\t\t\t\tsoc-max-trip {\n"
                    "\t\t\t\t\ttemperature = <0xc350>;\n"
                    "\t\t\t\t\thysteresis = <(-2000)>;\n"
                    "\t\t\t\t};\n\t\t\t};\n\t\t};\n")
        self.assert_fails("thermal token temperature x30")

    def test_polling_e_sensor_duplicados_hex(self):
        # polling-delay/thermal-sensors duplicados em hex nao
        # entravam no censo decimal (polling 0 / canais 0..28).
        self.mutate(f"{DTS}/mt6899.dtsi",
                    "\t\t\tpolling-delay = <0>;\n",
                    "\t\t\tpolling-delay = <0>;\n"
                    "\t\t\tpolling-delay = <0x3e8>;\n")
        self.assert_fails("thermal token polling-delay x30")

    def test_cooling_device_lista_esconde_phandle(self):
        # cooling-device = <0>, <&lvts 0 1>; escondia o phandle da
        # regex <&label ...>; e o cooling-maps tinha "referencia".
        self.append(f"{DTS}/mt6899.dtsi",
                    "\n/ { x { cooling-maps { m {"
                    " cooling-device = <0>, <&lvts 0 1>; }; }; }; };\n")
        self.assert_fails("cooling-device nao-canonico")

    def test_second_thermal_zones_block_in_soc(self):
        self.append(f"{DTS}/mt6899.dtsi",
                    "\n/ { thermal-zones { soc-max {"
                    " status = \"okay\"; }; }; };\n")
        self.assert_fails("thermal-zones must occur exactly once")


if __name__ == "__main__":
    unittest.main()
