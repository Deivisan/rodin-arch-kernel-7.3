#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Negativos lane 08 LVTS: flip/cooling sem calibracao+cooler.

NAO-FLASHABLE, HW=0, 29 zonas inertes, trip 119000, zero cooling
inventado. Roda: timeout 60 python3 -B -m unittest discover
-s tests -v (da raiz do staging).
"""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CHECKER = ROOT / "scripts/check_lvts_calib_cooling.py"
BASE_DTS = ROOT / "arch/arm64/boot/dts/mediatek/mt6899.dtsi"
SHA = "a" * 64


def fixture(status="disabled", extra=""):
    zones = []
    for i in range(29):
        typ = "critical" if i == 0 else "passive"
        zones.append(
            f'zone{i} {{ status = "disabled"; '
            f"polling-delay = <0>; "
            f"polling-delay-passive = <0>; "
            f"thermal-sensors = <&lvts {i}>; trips {{ t{i} {{ "
            f"temperature = <119000>; hysteresis = <2000>; "
            f'type = "{typ}"; }}; }}; }};')
    return (
        "lvts: thermal-sensor@10315000 {\n"
        '\tcompatible = "mediatek,mt6899-lvts";\n'
        "\t#thermal-sensor-cells = <1>;\n"
        "\treg = <0 0x10315000 0 0x1000>, <0 0x10316000 0 0x1000>,\n"
        "\t      <0 0x19004000 0 0x1000>, <0 0x13ff0000 0 0x1000>;\n"
        f'\tstatus = "{status}";\n}};\n'
        + "thermal-zones {\n" + "\n".join(zones) + "\n};\n" + extra)


COOLING = """
zone1 { cooling-maps { map0 { trip = <&t1>;
  cooling-device = <&cpu_cooler 0 1>; }; }; };
cpu_cooler: cpu-cooler { #cooling-cells = <2>;
  status = "okay"; };
"""


def proof(**over):
    doc = {
        "calibration": {
            "efuse_cells": [f"lvts_e_data{i}" for i in range(1, 10)],
            "hw_validated": True, "source": "vendor-src-ref",
            "sha256": SHA},
        "cooler": {"label": "cpu_cooler", "hw_validated": True,
                   "source": "hw-log-ref", "sha256": SHA},
        "deivison_ok": True}
    doc.update(over)
    return doc


def run(staging=ROOT, dts_text=None, proof_doc=None,
        dts_path=None):
    with tempfile.TemporaryDirectory() as tmp:
        cmd = [sys.executable, "-B", str(CHECKER),
               "--staging", str(staging)]
        if dts_text is not None:
            p = Path(tmp) / "f.dtsi"
            p.write_text(dts_text)
            cmd += ["--dts", str(p)]
        elif dts_path is not None:
            cmd += ["--dts", str(dts_path)]
        if proof_doc is not None:
            p = Path(tmp) / "proof.json"
            p.write_text(proof_doc if isinstance(proof_doc, str)
                         else json.dumps(proof_doc))
            cmd += ["--proof", str(p)]
        proc = subprocess.run(cmd, capture_output=True, text=True,
                              timeout=30)
        return proc.returncode, json.loads(proc.stdout)


class LvtsFlipGate(unittest.TestCase):
    def copy_staging(self):
        tmp = tempfile.mkdtemp(prefix="lvts08-")
        self.addCleanup(shutil.rmtree, tmp, True)
        dst = Path(tmp) / "staging"
        for rel in ("drivers/thermal/mt6899-lvts.c",
                    "drivers/thermal/mt6899-lvts.h",
                    "drivers/thermal/Kconfig.mt6899-lvts",
                    "drivers/thermal/Makefile.mt6899-lvts",
                    "arch/arm64/configs/rodin-73-lvts.config",
                    "Documentation/devicetree/bindings/thermal/"
                    "mediatek,mt6899-lvts.yaml"):
            d = dst / rel
            d.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / rel, d)
        return dst

    def mutate(self, rel, old, new):
        dst = self.copy_staging()
        path = dst / rel
        text = path.read_text()
        self.assertIn(old, text)
        path.write_text(text.replace(old, new, 1))
        return dst

    def assert_blocked(self, rc, out, needle):
        self.assertEqual(rc, 1, out)
        self.assertFalse(out["ok"])
        self.assertFalse(out["authorizes_flip"])
        self.assertTrue(any(needle in e for e in out["errors"]),
                        out)

    # --- positivos estruturais (nunca autorizam flip) ----------
    def test_positivo_fixture_29_zonas_inertes(self):
        rc, out = run(dts_text=fixture())
        self.assertEqual(rc, 0, out)
        self.assertEqual(out["zones"], 29)
        self.assertEqual(out["trip_mc"], 119000)
        self.assertFalse(out["authorizes_flip"])
        self.assertFalse(out["flashable"])
        self.assertEqual(out["hw"], 0)

    @unittest.skipUnless(BASE_DTS.is_file(), "base ausente")
    def test_positivo_dts_real_base(self):
        rc, out = run(dts_path=BASE_DTS)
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
                 str(ROOT / "tests/host_test_lvts.c"),
                 "-o", str(exe)], check=True,
                capture_output=True, text=True, timeout=30)
            proc = subprocess.run([str(exe)], capture_output=True,
                                  text=True, timeout=30)
        self.assertEqual(proc.returncode, 0)
        self.assertIn("PASS host_test", proc.stdout)

    # --- flip sem prova -----------------------------------------
    def test_neg_status_okay_sem_prova(self):
        rc, out = run(dts_text=fixture(status="okay"))
        self.assert_blocked(rc, out,
                            "FLIP_SEM_CALIBRACAO_EFUSE_PROVADA")
        self.assert_blocked(rc, out, "FLIP_SEM_COOLER_PROVADO")

    def test_neg_zona_okay_ou_sem_status(self):
        # Lane 06: zona armada/omissa sem calibracao reprova;
        # antes passava (so o no lvts era pinado).
        for bad in (fixture().replace(
                'zone0 { status = "disabled";',
                'zone0 { status = "okay";', 1),
                fixture().replace(
                    'zone0 { status = "disabled";', "zone0 {", 1)):
            rc, out = run(dts_text=bad)
            self.assert_blocked(rc, out, "DTS_ZONAS_STATUS")

    def test_neg_governor_e_polling_ausente(self):
        bad = fixture().replace(
            'zone0 { status = "disabled";',
            'zone0 { thermal-governor = "user_space"; '
            'status = "disabled";', 1)
        rc, out = run(dts_text=bad)
        self.assert_blocked(rc, out, "DTS_GOVERNOR_SEM_CALIBRACAO")
        bad = fixture().replace("polling-delay = <0>; ", "", 1)
        rc, out = run(dts_text=bad)
        self.assert_blocked(rc, out, "DTS_POLLING_AUSENTE")

    def test_neg_config_y_e_malformada(self):
        for bad in ("CONFIG_MTK_MT6899_LVTS_THERMAL=y",
                    "CONFIG_MTK_MT6899_LVTS_THERMAL=m",
                    'CONFIG_MTK_MT6899_LVTS_THERMAL="false"',
                    "CONFIG_MTK_MT6899_LVTS_THERMAL=1"):
            dst = self.mutate(
                "arch/arm64/configs/rodin-73-lvts.config",
                "# CONFIG_MTK_MT6899_LVTS_THERMAL is not set", bad)
            rc, out = run(staging=dst, dts_text=fixture())
            self.assertEqual(rc, 1, (bad, out))

    def test_neg_gate_true_e_kconfig_default(self):
        dst = self.mutate("drivers/thermal/mt6899-lvts.h",
                          ".calibration_described = false",
                          ".calibration_described = true")
        rc, out = run(staging=dst, dts_text=fixture())
        self.assert_blocked(rc, out, "FLIP_SEM_")
        dst = self.mutate("drivers/thermal/Kconfig.mt6899-lvts",
                          "\tdepends on THERMAL_OF && OF",
                          "\tdepends on THERMAL_OF && OF\n"
                          "\tdefault y")
        rc, out = run(staging=dst, dts_text=fixture())
        self.assert_blocked(rc, out, "FLIP_SEM_")

    def test_neg_binding_aberto(self):
        dst = self.mutate(
            "Documentation/devicetree/bindings/thermal"
            "/mediatek,mt6899-lvts.yaml",
            "unevaluatedProperties: false",
            "unevaluatedProperties: true")
        rc, out = run(staging=dst, dts_text=fixture())
        self.assert_blocked(rc, out, "FLIP_SEM_")

    def test_neg_binding_denylist_aberta_ou_removida(self):
        # "prop: false" e denylist (positivo); abrir a prop ou
        # remover a denylist sem prova = flip, segue rejeitado.
        rel = ("Documentation/devicetree/bindings/thermal"
               "/mediatek,mt6899-lvts.yaml")
        for old, new in (
                ("  clocks: false",
                 "  clocks:\n    maxItems: 1"),
                ("  cooling-maps: false",
                 "  cooling-maps:\n    maxItems: 1"),
                ("  nvmem-cells: false\n", ""),
                ("  clocks: false",
                 "  clocks: false\n  clocks:\n"
                 "    maxItems: 1")):
            dst = self.mutate(rel, old, new)
            rc, out = run(staging=dst, dts_text=fixture())
            self.assert_blocked(rc, out, "FLIP_SEM_")

    def test_neg_escrita_hw_e_cooling_no_driver(self):
        for bad, needle in (
                ("writel(0, NULL);", "ACESSO_PROIBIDO:writel"),
                ("thermal_cooling_device_register(NULL);",
                 "ACESSO_PROIBIDO:thermal_cooling"),
                ("nvmem_cell_read(NULL);",
                 "ACESSO_PROIBIDO:nvmem_cell_read")):
            dst = self.mutate(
                "drivers/thermal/mt6899-lvts.c",
                "return mt6899_lvts_probe_guard(data, &dt);",
                bad + "\n\treturn mt6899_lvts_probe_guard"
                      "(data, &dt);")
            rc, out = run(staging=dst, dts_text=fixture())
            self.assert_blocked(rc, out, needle)

    # --- cooling-map: sintaxe perfeita nao e prova --------------
    def test_neg_cooling_map_sem_prova(self):
        rc, out = run(dts_text=fixture(extra=COOLING))
        self.assert_blocked(
            rc, out, "COOLING_MAP_SEM_CALIBRACAO_EFUSE_PROVADA")
        self.assert_blocked(rc, out,
                            "COOLING_MAP_SEM_COOLER_PROVADO")

    def test_neg_cooling_cells_orfao(self):
        rc, out = run(dts_text=fixture(
            extra="x: x { #cooling-cells = <2>; };\n"))
        self.assert_blocked(rc, out, "COOLING_")

    def test_neg_cooling_alvo_divergente_da_prova(self):
        bad = COOLING.replace("cpu_cooler", "gpu_cooler")
        rc, out = run(dts_text=fixture(extra=bad),
                      proof_doc=proof())
        self.assert_blocked(rc, out,
                            "COOLING_MAP_ALVO!=COOLER_PROVADO")

    def test_cooling_com_prova_estrutural_nao_autoriza(self):
        rc, out = run(dts_text=fixture(extra=COOLING),
                      proof_doc=proof())
        self.assertEqual(rc, 0, out)
        self.assertFalse(out["authorizes_flip"])
        self.assertTrue(out["calibration_proven"])
        self.assertEqual(out["cooler_proven"], "cpu_cooler")

    # --- prova malformada/parcial -------------------------------
    def test_neg_prova_tipos_e_parcial(self):
        cases = []
        d = proof(); d["deivison_ok"] = "true"; cases.append(d)
        d = proof(); d["deivison_ok"] = 1; cases.append(d)
        d = proof()
        d["calibration"]["hw_validated"] = "false"; cases.append(d)
        d = proof()
        d["calibration"]["efuse_cells"] = \
            d["calibration"]["efuse_cells"][:8]; cases.append(d)
        d = proof()
        d["calibration"]["efuse_cells"][8] = "lvts_e_data1"
        cases.append(d)
        d = proof(); d["cooler"]["sha256"] = "xyz"; cases.append(d)
        d = proof(); d["extra"] = True; cases.append(d)
        d = proof(); del d["cooler"]; cases.append(d)
        for doc in cases:
            rc, out = run(dts_text=fixture(status="okay",
                                          extra=COOLING),
                          proof_doc=doc)
            self.assertEqual(rc, 1, (doc, out))
            self.assertFalse(out["authorizes_flip"])
        rc, out = run(dts_text=fixture(), proof_doc="{nao-json")
        self.assertEqual(rc, 1, out)

    def test_neg_nvmem_parcial_no_dts(self):
        names = ", ".join(f'"lvts_e_data{i}"'
                          for i in range(1, 9))
        text = fixture().replace(
            '\tstatus = "disabled";',
            f"\tnvmem-cells = <&efuse 0>;\n"
            f"\tnvmem-cell-names = {names};\n"
            '\tstatus = "disabled";')
        rc, out = run(dts_text=text)
        self.assert_blocked(rc, out, "DTS_NVMEM_CELLS!=")

    # --- zonas/trip inventados -----------------------------------
    def test_neg_trip_zona_polling_tipo(self):
        cases = [
            fixture().replace("temperature = <119000>",
                              "temperature = <85000>", 1),
            fixture().replace("<&lvts 28>", "<&lvts 0>"),
            fixture().replace("polling-delay = <0>",
                              "polling-delay = <1000>", 1),
            fixture().replace('type = "passive"',
                              'type = "critical"', 1),
            fixture().replace("hysteresis = <2000>",
                              "hysteresis = <0>", 1),
        ]
        for text in cases:
            rc, out = run(dts_text=text)
            self.assertEqual(rc, 1, out)

    def test_neg_ilegivel_exit2(self):
        rc, out = run(staging=ROOT / "nao-existe")
        self.assertEqual(rc, 2)
        self.assertFalse(out["authorizes_flip"])


if __name__ == "__main__":
    unittest.main()
