#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Host tests orfaos plugados (noite-0650 lane07): compila+roda
host_test_lvts_calib.c, host_test_lvts_gate.c,
host_test_pmdomain.c, host_test_ufs_mt6899_gate.c,
host_test_mtk_wdt_mt6899_gate.c e host_test_rodin_battery_gate.c
(orfaos novos em 1c08693, lane28) contra os headers reais, no padrao
dos pares (test_mt6899_bp_seq/test_pmdomain_gate): cc
-std=c11 -Wall -Wextra -Werror, rc propaga, e mutante de header
por arquivo tem que reprovar (compilacao ou run). Gate
fail-closed: nenhum mutante inventa calibracao nem sucesso.
NAO-FLASHABLE, HW=0, enforcement apenas, zero celula.
"""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CC = shutil.which("cc") or shutil.which("gcc")

# nome -> (host_c, include_dirs, header_mutavel, mutantes)
# mutante: (ancora, substituicao) no header; ancora ausente = FAIL
CASES = {
    "lvts_calib": (
        "tests/host_test_lvts_calib.c",
        ["drivers/thermal"],
        "drivers/thermal/mt6899-lvts-calib.h",
        {
            # enable gate ganha sucesso: teste exige -ENODEV
            "enable-sucesso": (
                "if (ret)\n\t\treturn ret;\n\treturn -ENODEV;\n}\n"
                "\n/*\n * Coefficient extraction",
                "if (ret)\n\t\treturn ret;\n\treturn 0;\n}\n"
                "\n/*\n * Coefficient extraction"),
            # layout drift vs oraculo independente do teste
            "comprimento-celula": (
                "52U, 8U, 4U, 12U, 20U, 4U, 4U, 8U, 4U,",
                "48U, 8U, 4U, 12U, 20U, 4U, 4U, 8U, 4U,"),
        },
    ),
    "lvts_gate": (
        "tests/host_test_lvts_gate.c",
        [],
        "drivers/thermal/mt6899-lvts-gate.h",
        {
            "gate-sucesso": ("\treturn -ENODEV;\n}",
                             "\treturn 0;\n}"),
            "canais-28": ("#define MT6899_LVTS_GATE_NUM_CHANNELS 29U",
                          "#define MT6899_LVTS_GATE_NUM_CHANNELS 28U"),
        },
    ),
    "pmdomain": (
        "tests/host_test_pmdomain.c",
        ["tests/pmdomain-stub-include",
         "drivers/pmdomain/mediatek"],
        "drivers/pmdomain/mediatek/mt6899-pm-domains.h",
        {
            # flip enable com 0 steps lowered: #error do header
            "enable-flip": (
                "#define MT6899_SCPSYS_ENABLE_ALLOWED\t0",
                "#define MT6899_SCPSYS_ENABLE_ALLOWED\t1"),
            "md-ctl-shift": (".ctl_offs = 0xE00,",
                             ".ctl_offs = 0xE04,"),
        },
    ),
    "wdt_mt6899_gate": (
        "tests/host_test_mtk_wdt_mt6899_gate.c",
        [],
        "drivers/watchdog/mtk-wdt-mt6899-rodin-gate.h",
        {
            # flip do lock de arm: #error do header reprova
            "arm-enable": ("#define MT6899_WDT_ARM_ENABLED 0",
                           "#define MT6899_WDT_ARM_ENABLED 1"),
            # probe da identidade exata ganha sucesso
            "probe-sucesso": (
                "\t/* Identity exact, policy never-arm: "
                "refuse the bind. */\n\treturn -ENODEV;",
                "\t/* Identity exact, policy never-arm: "
                "refuse the bind. */\n\treturn 0;"),
        },
    ),
    "battery_gate": (
        "tests/host_test_rodin_battery_gate.c",
        ["drivers/power/supply"],
        "drivers/power/supply/rodin-battery-gate.h",
        {
            # sem ET7480 o gate ganha sucesso
            "sem-et7480-sucesso": (
                "\tif (!in->et7480_present)\n"
                "\t\treturn -RODIN_BAT_ENODEV;",
                "\tif (!in->et7480_present)\n"
                "\t\treturn 0;"),
            # escrita de carga ganha sucesso
            "escrita-sucesso": (
                "rodin_battery_write_charge_enable(int enable)\n"
                "{\n\t(void)enable;\n"
                "\treturn -RODIN_BAT_EPERM;",
                "rodin_battery_write_charge_enable(int enable)\n"
                "{\n\t(void)enable;\n\treturn 0;"),
        },
    ),
    "ufs_gate": (
        "tests/host_test_ufs_mt6899_gate.c",
        [],
        "drivers/ufs/host/ufs-mt6899-gate.h",
        {
            "probe-sucesso": (
                "static inline int ufs_mt6899_probe_gate(void)\n"
                "{\n\treturn -ENODEV;\n}",
                "static inline int ufs_mt6899_probe_gate(void)\n"
                "{\n\treturn 0;\n}"),
            "write-enable": ("#define UFS_MT6899_WRITE_ENABLED 0",
                             "#define UFS_MT6899_WRITE_ENABLED 1"),
        },
    ),
}


def build_and_run(tmp, host_c, include_dirs, extra_include=None,
                  host_src=None):
    exe = Path(tmp) / "host_test_bin"
    cmd = [CC, "-std=c11", "-Wall", "-Wextra", "-Werror"]
    if extra_include:
        cmd += ["-I", str(extra_include)]
    for d in include_dirs:
        cmd += ["-I", str(ROOT / d)]
    cmd += [str(host_src or ROOT / host_c), "-o", str(exe)]
    r = subprocess.run(cmd, capture_output=True, text=True,
                       timeout=60)
    if r.returncode != 0:
        return r.returncode, r.stdout + r.stderr
    r = subprocess.run([str(exe)], capture_output=True, text=True,
                       timeout=60)
    return r.returncode, r.stdout + r.stderr


class HostOrfaos(unittest.TestCase):
    def test_cc_presente(self):
        # fail-closed: sem compilador host nao e skip silencioso
        self.assertIsNotNone(CC, "cc/gcc ausente no runner")

    def run_case(self, name):
        host_c, incs, header, mutants = CASES[name]
        with tempfile.TemporaryDirectory() as tmp:
            rc, out = build_and_run(tmp, host_c, incs)
            self.assertEqual(rc, 0, f"{name} host rc={rc}\n{out}")
            self.assertIn("PASS", out, name)
            src = (ROOT / header).read_text(encoding="utf-8")
            for mname, (old, new) in sorted(mutants.items()):
                self.assertIn(old, src,
                              f"{name}/{mname}: ancora ausente")
                mdir = Path(tmp) / f"{name}-{mname}"
                # header mutado no mesmo layout relativo: cobre
                # include por -I e include relativo ../drivers/...
                (mdir / Path(header).parent).mkdir(parents=True)
                (mdir / header).write_text(
                    src.replace(old, new, 1), encoding="utf-8")
                host_src = None
                if not incs:
                    # include relativo: copia o .c p/ arvore mutada
                    (mdir / "tests").mkdir()
                    host_src = mdir / host_c
                    shutil.copyfile(ROOT / host_c, host_src)
                rc, out = build_and_run(
                    tmp, host_c, incs,
                    extra_include=mdir / Path(header).parent,
                    host_src=host_src)
                self.assertNotEqual(
                    rc, 0,
                    f"{name}/{mname}: mutante PASSOU\n{out}")

    def test_lvts_calib(self):
        self.run_case("lvts_calib")

    def test_lvts_gate(self):
        self.run_case("lvts_gate")

    def test_pmdomain(self):
        self.run_case("pmdomain")

    def test_ufs_gate(self):
        self.run_case("ufs_gate")

    def test_wdt_mt6899_gate(self):
        self.run_case("wdt_mt6899_gate")

    def test_battery_gate(self):
        self.run_case("battery_gate")


if __name__ == "__main__":
    unittest.main()
