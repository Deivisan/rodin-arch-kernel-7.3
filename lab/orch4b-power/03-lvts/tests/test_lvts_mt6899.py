#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Testes lane 03-lvts: esqueleto fail-closed + negativos.

NAO-FLASHABLE, HW=0. Roda: timeout 60 python3 -B -m unittest
discover -s tests -v  (a partir da raiz do staging).
"""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CHECKER = ROOT / "scripts/check-lvts-mt6899.py"
# Worktree somente leitura, caminho relativo ao staging
# (orch4b-lanes/03-lvts -> ../../orch4-power2); opcional.
WT_DTS = (ROOT / "../../orch4-power2/arch/arm64/boot/dts/mediatek"
          "/mt6899.dtsi").resolve()

DTS_FIXTURE = """
lvts: thermal-sensor@10315000 {
\tcompatible = "mediatek,mt6899-lvts";
\t#thermal-sensor-cells = <1>;
\treg = <0 0x10315000 0 0x1000>, <0 0x10316000 0 0x1000>,
\t      <0 0x19004000 0 0x1000>, <0 0x13ff0000 0 0x1000>;
\tstatus = "disabled";
};
""" + "\n".join(
    f"zone{i} {{ thermal-sensors = <&lvts {i}>; }};" for i in range(29)
) + "\n"


def run_checker(staging, dts=None):
    cmd = [sys.executable, "-B", str(CHECKER), "--staging", str(staging)]
    if dts:
        cmd += ["--dts", str(dts)]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
    return proc.returncode, json.loads(proc.stdout)


class LvtsSkeleton(unittest.TestCase):
    def copy_staging(self):
        tmp = tempfile.mkdtemp(prefix="lvts-test-")
        self.addCleanup(shutil.rmtree, tmp, True)
        dst = Path(tmp) / "staging"
        shutil.copytree(ROOT, dst,
                        ignore=shutil.ignore_patterns("__pycache__"))
        return dst

    def mutate(self, rel, old, new):
        dst = self.copy_staging()
        path = dst / rel
        text = path.read_text()
        self.assertIn(old, text)
        path.write_text(text.replace(old, new, 1))
        return dst

    def test_positivo_staging_e_fixture(self):
        with tempfile.TemporaryDirectory() as tmp:
            dts = Path(tmp) / "fixture.dtsi"
            dts.write_text(DTS_FIXTURE)
            rc, out = run_checker(ROOT, dts)
        self.assertEqual(rc, 0, out)
        self.assertTrue(out["ok"])
        self.assertFalse(out["authorizes_flip"])
        self.assertEqual(out["zones"], 29)

    @unittest.skipUnless(WT_DTS.is_file(), "worktree ausente")
    def test_positivo_dts_real_disabled(self):
        rc, out = run_checker(ROOT, WT_DTS)
        self.assertEqual(rc, 0, out)
        self.assertEqual(out["zones"], 29)

    def test_host_guard_sempre_enodev(self):
        cc = shutil.which("cc") or shutil.which("gcc")
        if not cc:
            self.skipTest("sem compilador host")
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / "host_test"
            subprocess.run(
                [cc, "-std=c11", "-Wall", "-Wextra", "-Werror",
                 str(ROOT / "tests/host_test.c"), "-o", str(exe)],
                check=True, capture_output=True, text=True, timeout=30)
            proc = subprocess.run([str(exe)], capture_output=True,
                                  text=True, timeout=30)
        self.assertEqual(proc.returncode, 0)
        self.assertIn("PASS host_test", proc.stdout)

    def test_negativo_escrita_hw(self):
        dst = self.mutate("drivers/thermal/mt6899-lvts.c",
                          "return mt6899_lvts_probe_guard(data, &dt);",
                          "writel(0, NULL);\n\t"
                          "return mt6899_lvts_probe_guard(data, &dt);")
        rc, out = run_checker(dst)
        self.assertEqual(rc, 1)
        self.assertTrue(any("ACESSO_PROIBIDO:writel" in e
                            for e in out["errors"]), out)

    def test_negativo_cooling_inventado(self):
        dst = self.mutate("drivers/thermal/mt6899-lvts.c",
                          "return mt6899_lvts_probe_guard(data, &dt);",
                          "thermal_cooling_device_register(NULL);\n\t"
                          "return mt6899_lvts_probe_guard(data, &dt);")
        rc, out = run_checker(dst)
        self.assertEqual(rc, 1)
        self.assertTrue(any("cooling" in e for e in out["errors"]), out)

    def test_negativo_gate_flipado(self):
        dst = self.mutate("drivers/thermal/mt6899-lvts.h",
                          ".hw_validated = false",
                          ".hw_validated = true")
        rc, out = run_checker(dst)
        self.assertEqual(rc, 1)
        self.assertTrue(any("GATE_NAO_FALSE" in e
                            for e in out["errors"]), out)

    def test_negativo_config_on_e_malformada(self):
        for bad in ("CONFIG_MTK_MT6899_LVTS_THERMAL=y",
                    'CONFIG_MTK_MT6899_LVTS_THERMAL="false"'):
            dst = self.mutate(
                "arch/arm64/configs/rodin-73-lvts.config",
                "# CONFIG_MTK_MT6899_LVTS_THERMAL is not set", bad)
            rc, out = run_checker(dst)
            self.assertEqual(rc, 1, (bad, out))
            self.assertFalse(out["authorizes_flip"])

    def test_negativo_kconfig_default_y(self):
        dst = self.mutate("drivers/thermal/Kconfig.mt6899-lvts",
                          "\tdepends on THERMAL_OF && OF",
                          "\tdepends on THERMAL_OF && OF\n\tdefault y")
        rc, out = run_checker(dst)
        self.assertEqual(rc, 1)
        self.assertIn("KCONFIG_DEFAULT_ON", out["errors"])

    def test_negativo_binding_aberto(self):
        dst = self.mutate(
            "Documentation/devicetree/bindings/thermal"
            "/mediatek,mt6899-lvts.yaml",
            "additionalProperties: false",
            "additionalProperties: true")
        rc, out = run_checker(dst)
        self.assertEqual(rc, 1)
        self.assertTrue(any("BINDING" in e for e in out["errors"]), out)

    def test_negativo_dts_okay_e_cooling(self):
        with tempfile.TemporaryDirectory() as tmp:
            for bad in (DTS_FIXTURE.replace('"disabled"', '"okay"'),
                        DTS_FIXTURE + "x { cooling-maps { }; };\n",
                        DTS_FIXTURE.replace("<&lvts 28>", "<&lvts 0>")):
                dts = Path(tmp) / "bad.dtsi"
                dts.write_text(bad)
                rc, out = run_checker(ROOT, dts)
                self.assertEqual(rc, 1, out)

    def test_negativo_ilegivel_exit2(self):
        rc, out = run_checker(ROOT / "nao-existe")
        self.assertEqual(rc, 2)
        self.assertFalse(out["authorizes_flip"])


    # --- mutantes orch4b-checkers (fail-open cacados) ---

    def test_negativo_gate_true_depois_e_ioread(self):
        dst = self.copy_staging()
        c = dst / "drivers/thermal/mt6899-lvts.c"
        c.write_text(c.read_text() +
                     "\nstatic int evil(void){ struct{bool "
                     "hw_validated;} g; g.hw_validated=true; "
                     "return ioread32(0); }\n")
        rc, out = run_checker(dst)
        self.assertEqual(rc, 1, out)

    def test_negativo_makefile_obj_y_e_kconfig_select(self):
        dst = self.copy_staging()
        mk = dst / "drivers/thermal/Makefile.mt6899-lvts"
        mk.write_text(mk.read_text() + "obj-y += mt6899-lvts.o\n")
        rc, out = run_checker(dst)
        self.assertEqual(rc, 1, out)
        dst = self.copy_staging()
        kc = dst / "drivers/thermal/Kconfig.mt6899-lvts"
        kc.write_text(kc.read_text() + "\nconfig EVIL\n"
                      "\tdef_bool y\n"
                      "\tselect MTK_MT6899_LVTS_THERMAL\n")
        rc, out = run_checker(dst)
        self.assertEqual(rc, 1, out)

    def test_negativo_binding_clocks_quoted(self):
        dst = self.copy_staging()
        y = (dst / "Documentation/devicetree/bindings/thermal"
             "/mediatek,mt6899-lvts.yaml")
        y.write_text(y.read_text() + '\n  "clocks":\n    maxItems: 1\n')
        rc, out = run_checker(dst)
        self.assertEqual(rc, 1, out)

if __name__ == "__main__":
    unittest.main()
