#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Testes do checker thermal/LVTS (fail-closed). NAO-FLASHABLE, HW=0.

Positivo: copia temporaria do DTS real + defconfig com o fragmento
corretivo aplicado (substituicao de linha) -> PASS, authorizes_flip
false. Negativos: cada mutacao deve bloquear com o codigo esperado.
A arvore real atual deve FAIL exatamente pelos 2 CONFIG de escrita
userspace (achado da auditoria), provando que nao e cosmetico.

Rodar: THERMAL_LVTS_TREE=<worktree> python3 -B -m unittest -v \
  tests.test_thermal_lvts_checker   (a partir do staging)
Sem a env, usa ../../orch4-power relativo a este arquivo.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

STAGING = Path(__file__).resolve().parent.parent
CHECKER = STAGING / "scripts" / "check-rodin-thermal-lvts-disabled.py"
TREE = Path(os.environ.get("THERMAL_LVTS_TREE", STAGING.parent.parent / "orch4-power"))
DTS_SRC = TREE / "arch/arm64/boot/dts/mediatek"
CFG_SRC = TREE / "arch/arm64/configs/rodin_defconfig"


def fixed_config(text):
    text = text.replace("CONFIG_THERMAL_EMULATION=y",
                        "# CONFIG_THERMAL_EMULATION is not set")
    text = text.replace("CONFIG_THERMAL_GOV_USER_SPACE=y",
                        "# CONFIG_THERMAL_GOV_USER_SPACE is not set")
    return text


class ThermalLvtsChecker(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="lvts-test-"))
        self.dts = self.tmp / "dts"
        shutil.copytree(DTS_SRC, self.dts)
        self.cfg = self.tmp / "rodin_defconfig"
        self.cfg.write_text(fixed_config(CFG_SRC.read_text()))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run_checker(self, dts=None, cfg=None):
        proc = subprocess.run(
            [sys.executable, "-B", str(CHECKER),
             "--dts-dir", str(dts or self.dts),
             "--defconfig", str(cfg or self.cfg)],
            capture_output=True, text=True, timeout=30)
        return proc.returncode, json.loads(proc.stdout)

    def mutate_soc(self, old, new, count=1):
        p = self.dts / "mt6899.dtsi"
        s = p.read_text()
        self.assertIn(old, s)
        p.write_text(s.replace(old, new, count))

    def test_positivo_fragmento_aplicado(self):
        rc, out = self.run_checker()
        self.assertEqual(rc, 0, out)
        self.assertTrue(out["structural_ok"])
        self.assertFalse(out["authorizes_flip"])
        self.assertEqual(out["zones"], 29)
        self.assertEqual(out["channels"], list(range(29)))

    def test_arvore_real_atual_falha_no_achado(self):
        rc, out = self.run_checker(dts=DTS_SRC, cfg=CFG_SRC)
        self.assertEqual(rc, 1)
        self.assertEqual(sorted(out["blockers"]), [
            "CONFIG_ESCRITA_USERSPACE_ON:CONFIG_THERMAL_EMULATION=y",
            "CONFIG_ESCRITA_USERSPACE_ON:CONFIG_THERMAL_GOV_USER_SPACE=y",
        ])

    def test_lvts_okay_bloqueia(self):
        # primeiro disabled apos o compatible do lvts
        p = self.dts / "mt6899.dtsi"
        s = p.read_text()
        i = s.index('"mediatek,mt6899-lvts"')
        j = s.index('status = "disabled";', i)
        p.write_text(s[:j] + 'status = "okay";' + s[j + len('status = "disabled";'):])
        rc, out = self.run_checker()
        self.assertEqual(rc, 1)
        self.assertIn("LVTS_NAO_DISABLED", out["blockers"])

    def test_cooling_map_inventado_bloqueia(self):
        self.mutate_soc("\t\tsoc-max {\n",
                        "\t\tsoc-max {\n\t\t\tcooling-maps { map0 { trip = <&soc-max-trip>; }; };\n")
        rc, out = self.run_checker()
        self.assertEqual(rc, 1)
        self.assertTrue(any(b.startswith("COOLING_PRESENTE") for b in out["blockers"]))

    def test_trip_inventado_bloqueia(self):
        self.mutate_soc("temperature = <119000>;", "temperature = <85000>;")
        rc, out = self.run_checker()
        self.assertEqual(rc, 1)
        self.assertIn("TRIP_TEMP_NAO_VENDOR", out["blockers"])

    def test_canal_duplicado_bloqueia(self):
        self.mutate_soc("thermal-sensors = <&lvts 28>;", "thermal-sensors = <&lvts 0>;")
        rc, out = self.run_checker()
        self.assertEqual(rc, 1)
        self.assertTrue(any(b.startswith("CANAIS_DIVERGENTES") for b in out["blockers"]))

    def test_segundo_okay_bloqueia(self):
        p = self.dts / "mt6899-rodin.dts"
        s = p.read_text()
        self.assertIn('&uart1 {\n\tstatus = "disabled";', s)
        p.write_text(s.replace('&uart1 {\n\tstatus = "disabled";',
                               '&uart1 {\n\tstatus = "okay";'))
        rc, out = self.run_checker()
        self.assertEqual(rc, 1)
        self.assertTrue(any(b.startswith("OKAY_COUNT") for b in out["blockers"]))

    def test_config_duplicada_e_malformada_bloqueiam(self):
        self.cfg.write_text(self.cfg.read_text() +
                            'CONFIG_THERMAL_EMULATION="false"\n')
        rc, out = self.run_checker()
        self.assertEqual(rc, 1)
        self.assertIn("CONFIG_DUPLICADA:CONFIG_THERMAL_EMULATION", out["blockers"])
        self.assertTrue(any(b.startswith("CONFIG_VALOR_MALFORMADO")
                            for b in out["blockers"]))

    def test_ilegivel_exit2(self):
        rc, out = self.run_checker(dts=self.tmp / "nao-existe",
                                   cfg=self.tmp / "nao-existe")
        self.assertEqual(rc, 2)
        self.assertFalse(out["authorizes_flip"])


if __name__ == "__main__":
    unittest.main()
