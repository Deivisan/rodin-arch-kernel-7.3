#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Lane 39 LVTS: calibracao exata + cooling sem inventar.

NAO-FLASHABLE, HW=0. Roda: timeout 60 python3 -B -m unittest
discover -s tests -v (da raiz do staging 39).
"""
import itertools
import json
import os
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CHECKER = ROOT / "scripts/check_lvts39_calib_cooling.py"
REAL_STAGING = Path(os.environ.get(
    "LVTS39_STAGING",
    "/home/hatch/workspace/kernel/metodologia-lanes/"
    "22-ci-fix/wt"))
SHA = "a" * 64
LENGTHS = [52, 8, 4, 12, 20, 4, 4, 8, 4]


def dts_fixture(status="disabled", extra="", node_extra=""):
    zones = []
    for i in range(29):
        typ = "critical" if i == 0 else "passive"
        zones.append(
            f"zone{i} {{ polling-delay = <0>; "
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
        f"{node_extra}"
        f'\tstatus = "{status}";\n}};\n'
        + "\n".join(zones) + "\n" + extra)


COOLING = """
zone1 { cooling-maps { map0 { trip = <&t1>;
  cooling-device = <&cpu_cooler 0 1>; }; }; };
cpu_cooler: cpu-cooler { #cooling-cells = <2>;
  status = "okay"; };
"""


def proof():
    return {
        "calibration": {
            "efuse_cells": [f"lvts_e_data{i}"
                            for i in range(1, 10)],
            "cell_lengths": list(LENGTHS),
            "total_bytes": 116, "words": 29,
            "provider": "mediatek,devinfo",
            "fallback_active": False,
            "hw_validated": True, "source": "hw-log-ref",
            "sha256": SHA},
        "cooler": {"label": "cpu_cooler", "hw_validated": True,
                   "source": "hw-log-ref", "sha256": SHA},
        "deivison_ok": True}


def write_staging(base, mutate=None):
    files = {
        "drivers/thermal/mt6899-lvts.c":
            '"mediatek,mt6899-lvts"\n'
            "mt6899_lvts_probe_guard return -ENODEV\n"
            "return -ENODEV return -ENODEV\n"
            "of_property_present\n",
        "drivers/thermal/mt6899-lvts.h":
            '"mediatek,mt6899-lvts"\n'
            ".num_reg_windows = 4, .num_channels = 29,\n"
            ".hw_validated = false, "
            ".calibration_described = false,\n"
            ".providers_described = false, "
            ".cooling_allowed = false,\n",
        "drivers/thermal/Kconfig.mt6899-lvts":
            "config MTK_MT6899_LVTS_THERMAL\n",
        "drivers/thermal/Makefile.mt6899-lvts":
            "obj-$(CONFIG_MTK_MT6899_LVTS_THERMAL) += "
            "mt6899-lvts.o\n",
        "arch/arm64/configs/rodin-73-lvts.config":
            "# CONFIG_MTK_MT6899_LVTS_THERMAL is not set\n"
            "# CONFIG_THERMAL_EMULATION is not set\n"
            "# CONFIG_THERMAL_GOV_USER_SPACE is not set\n",
        "Documentation/devicetree/bindings/thermal/"
        "mediatek,mt6899-lvts.yaml":
            "const: mediatek,mt6899-lvts\n"
            "additionalProperties: false\n",
    }
    if mutate:
        rel, old, new = mutate
        assert old in files[rel], rel
        files[rel] = files[rel].replace(old, new, 1)
    for rel, content in files.items():
        p = base / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content)
    return base


_counter = itertools.count()


def workdir():
    """Staging-local scratch (tempfile unusable in this VM)."""
    base = (ROOT / "logs" / "test-work"
            / f"{os.getpid()}-{next(_counter)}")
    shutil.rmtree(base, ignore_errors=True)
    base.mkdir(parents=True)
    return base


def run(staging, dts_text=None, proof_doc=None):
    tmp = workdir()
    try:
        cmd = [sys.executable, "-B", str(CHECKER),
               "--staging", str(staging)]
        if dts_text is not None:
            p = tmp / "f.dtsi"
            p.write_text(dts_text)
            cmd += ["--dts", str(p)]
        if proof_doc is not None:
            p = tmp / "proof.json"
            p.write_text(proof_doc if isinstance(proof_doc, str)
                         else json.dumps(proof_doc))
            cmd += ["--proof", str(p)]
        proc = subprocess.run(cmd, capture_output=True, text=True,
                              timeout=30)
        return proc.returncode, json.loads(proc.stdout)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


class Lvts39(unittest.TestCase):
    def setUp(self):
        self._tmp = workdir()
        self.addCleanup(shutil.rmtree, self._tmp, True)
        self.staging = write_staging(self._tmp / "staging")

    def assert_blocked(self, rc, out, needle):
        self.assertEqual(rc, 1, out)
        self.assertFalse(out["ok"])
        self.assertFalse(out["authorizes_flip"])
        self.assertEqual(out["hw"], 0)
        self.assertFalse(out["flashable"])
        self.assertTrue(any(needle in e for e in out["errors"]),
                        out)

    # --- positivos inertes (nunca autorizam flip) --------------
    def test_positivo_29_zonas_zero_cooling(self):
        rc, out = run(self.staging, dts_fixture())
        self.assertEqual(rc, 0, out)
        self.assertEqual(out["zones"], 29)
        self.assertEqual(out["cooling_targets"], [])
        self.assertFalse(out["calibration_proven"])
        self.assertEqual(
            out["calibration_shape"]["cell_lengths"], LENGTHS)
        self.assertFalse(out["authorizes_flip"])

    @unittest.skipUnless(
        (REAL_STAGING / "drivers/thermal/mt6899-lvts.c").exists(),
        "staging estrutural lane08 ausente")
    def test_positivo_staging_real_lane08(self):
        rc, out = run(REAL_STAGING)
        self.assertEqual(rc, 0, out)
        self.assertEqual(out["zones"], 29)
        self.assertEqual(out["cooling_targets"], [])

    def test_prova_completa_cooling_estrutural_sem_flip(self):
        rc, out = run(self.staging, dts_fixture(extra=COOLING),
                      proof())
        self.assertEqual(rc, 0, out)
        self.assertTrue(out["calibration_proven"])
        self.assertFalse(out["authorizes_flip"])

    # --- cooling/flip sem prova --------------------------------
    def test_cooling_map_sem_prova_bloqueia(self):
        rc, out = run(self.staging, dts_fixture(extra=COOLING))
        self.assert_blocked(
            rc, out, "COOLING_MAP_SEM_CALIBRACAO_EXATA_PROVADA")

    def test_cooling_cells_sozinho_bloqueia(self):
        rc, out = run(self.staging, dts_fixture(
            extra="x { #cooling-cells = <2>; };\n"))
        self.assert_blocked(rc, out, "COOLING_MAP_SEM")

    def test_status_okay_sem_prova_bloqueia(self):
        rc, out = run(self.staging, dts_fixture(status="okay"))
        self.assert_blocked(rc, out, "FLIP_SEM_CALIBRACAO")

    def test_nvmem_cells_exatas_sem_prova_bloqueia(self):
        names = ", ".join(
            f'"lvts_e_data{i}"' for i in range(1, 10))
        rc, out = run(self.staging, dts_fixture(
            node_extra=f"\tnvmem-cell-names = {names};\n"
                       "\tnvmem-cells = <&efuse 0>;\n"))
        self.assert_blocked(rc, out, "FLIP_SEM_CALIBRACAO")

    def test_nvmem_cells_parciais_bloqueia(self):
        rc, out = run(self.staging, dts_fixture(
            node_extra='\tnvmem-cell-names = "lvts_e_data1";\n'
                       "\tnvmem-cells = <&efuse 0>;\n"))
        self.assert_blocked(rc, out, "DTS_NVMEM_CELLS!=")

    def test_config_y_bloqueia(self):
        staging = write_staging(
            self._tmp / "s2",
            ("arch/arm64/configs/rodin-73-lvts.config",
             "# CONFIG_MTK_MT6899_LVTS_THERMAL is not set",
             "CONFIG_MTK_MT6899_LVTS_THERMAL=y"))
        rc, out = run(staging, dts_fixture())
        self.assert_blocked(rc, out, "FLIP_SEM_CALIBRACAO")

    def test_gate_true_bloqueia(self):
        staging = write_staging(
            self._tmp / "s3",
            ("drivers/thermal/mt6899-lvts.h",
             ".cooling_allowed = false",
             ".cooling_allowed = true"))
        rc, out = run(staging, dts_fixture())
        self.assert_blocked(rc, out, "FLIP_SEM_CALIBRACAO")

    def test_binding_nvmem_aberto_bloqueia(self):
        staging = write_staging(
            self._tmp / "s4",
            ("Documentation/devicetree/bindings/thermal/"
             "mediatek,mt6899-lvts.yaml",
             "additionalProperties: false",
             "  nvmem-cells: true\n"
             "additionalProperties: false"))
        rc, out = run(staging, dts_fixture())
        self.assert_blocked(rc, out, "FLIP_SEM_CALIBRACAO")

    # --- prova de calibracao defeituosa ------------------------
    def _proof_blocked(self, mutate, needle):
        doc = proof()
        mutate(doc)
        rc, out = run(self.staging, dts_fixture(extra=COOLING),
                      doc)
        self.assert_blocked(rc, out, needle)

    def test_prova_redistribuida_mesmo_total_bloqueia(self):
        def m(doc):
            doc["calibration"]["cell_lengths"][0] -= 4
            doc["calibration"]["cell_lengths"][1] += 4
        self._proof_blocked(m, "CALIBRACAO_COMPRIMENTOS!=")

    def test_prova_celula_curta_bloqueia(self):
        def m(doc):
            doc["calibration"]["cell_lengths"][8] = 0
        self._proof_blocked(m, "CALIBRACAO_COMPRIMENTOS!=")

    def test_prova_fallback_ativo_bloqueia(self):
        def m(doc):
            doc["calibration"]["fallback_active"] = True
        self._proof_blocked(m, "CALIBRACAO_FALLBACK")

    def test_prova_fallback_omitido_bloqueia(self):
        def m(doc):
            del doc["calibration"]["fallback_active"]
        self._proof_blocked(m, "CALIBRACAO_CHAVES_INVALIDAS")

    def test_prova_provider_trocado_bloqueia(self):
        def m(doc):
            doc["calibration"]["provider"] = "mediatek,mt6363"
        self._proof_blocked(m, "CALIBRACAO_PROVIDER!=")

    def test_prova_total_words_errados_bloqueia(self):
        def m(doc):
            doc["calibration"]["total_bytes"] = 112
            doc["calibration"]["words"] = 28
        self._proof_blocked(m, "CALIBRACAO_TOTAL_BYTES!=116")

    def test_prova_bool_como_int_bloqueia(self):
        def m(doc):
            doc["calibration"]["hw_validated"] = 1
            doc["deivison_ok"] = 1
        self._proof_blocked(m, "PROOF_SEM_OK_DEIVISON")

    def test_prova_source_fallback_bloqueia(self):
        def m(doc):
            doc["calibration"]["source"] = "fallback default coef"
        self._proof_blocked(m, "CALIBRACAO_SOURCE_INVALIDA")

    def test_prova_cooler_alvo_divergente_bloqueia(self):
        def m(doc):
            doc["cooler"]["label"] = "gpu_cooler"
        self._proof_blocked(m, "COOLING_MAP_ALVO!=")

    def test_prova_chave_extra_bloqueia(self):
        def m(doc):
            doc["extra"] = True
        self._proof_blocked(m, "PROOF_CHAVES_INVALIDAS")

    def test_prova_json_malformado_bloqueia(self):
        rc, out = run(self.staging, dts_fixture(extra=COOLING),
                      "{nao-json")
        self.assert_blocked(rc, out, "PROOF_JSON_MALFORMADO")


if __name__ == "__main__":
    unittest.main()
