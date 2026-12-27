#!/usr/bin/env python3
"""MT6363 charger rodin: orfao fechado, fail-closed, HW=0.

Noite-0142 lane04 (dedupe: fix 81d914d cobriu MFD/regulator;
noite-0112/07-mt6363 vazia). O charger era o resto orfao:
drivers/power/supply/mt6363-charger-rodin.c sem Kconfig/Makefile,
sem pin no defconfig e sem teste -- nunca compilava nem era
auditado. Este teste trava o fechamento: simbolo _RODIN pinado
off (defconfig == seed-off, espelho power-failclosed), gate puro
compilado em host com tabela-verdade completa, zero API de
atuacao, sem no DTS/binding p/ o compatible (binding MFD so
admite regulators@30) e mutantes que ligariam a carga reprovam.
Sem flash/reboot/UFS/DL0; NAO-FLASHABLE.
"""
import pathlib
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
PS = ROOT / "drivers/power/supply"
SRC = (PS / "mt6363-charger-rodin.c").read_text()
GATE = PS / "mt6363-charger-gate.h"
KCONFIG = (PS / "Kconfig.mt6363-charger-rodin").read_text()
MAKEFILE = (PS / "Makefile.mt6363-charger-rodin").read_text()
CFG = ROOT / "arch/arm64/configs"
PIN = "# CONFIG_CHARGER_MT6363_RODIN is not set"

FORBIDDEN = (
    "regmap_write", "regmap_read", "regmap_update_bits",
    "spmi_ext_register_write", "i2c_smbus", "power_supply_register",
    "devm_power_supply_register", ".set_property =",
    "POWER_SUPPLY_PROP_CURRENT_MAX", "POWER_SUPPLY_PROP_VOLTAGE_MAX",
    "EPROBE_DEFER", "ioremap",
)


def violations(src, kconfig, makefile, configs):
    bad = [t for t in FORBIDDEN if t in src]
    if ".limits_validated = 0" not in src:
        bad.append("limits-validated-nao-zero")
    if "mt6363_charger_gate(&in)" not in src:
        bad.append("gate-removido")
    if "return -ENODATA;" not in src:
        bad.append("get-property-inventa-valor")
    if "config CHARGER_MT6363_RODIN" not in kconfig:
        bad.append("kconfig-sem-simbolo")
    if "depends on POWER_SUPPLY && OF" not in kconfig:
        bad.append("kconfig-sem-depends")
    if "obj-$(CONFIG_CHARGER_MT6363_RODIN)\t+= mt6363-charger-rodin.o" \
            not in makefile:
        bad.append("makefile-sem-objeto")
    for name, text in configs.items():
        lines = [ln.strip() for ln in text.splitlines()
                 if "CHARGER_MT6363_RODIN" in ln]
        if lines != [PIN]:
            bad.append(f"pin-{name}:{lines}")
    return bad


def configs():
    return {n: (CFG / n).read_text() for n in (
        "rodin_defconfig", "seed-off.config",
        "rodin-73-power-failclosed.config")}


class Mt6363ChargerRodin(unittest.TestCase):
    def test_fechamento_orfao(self):
        self.assertEqual(violations(SRC, KCONFIG, MAKEFILE, configs()), [])

    def test_sem_no_dts_nem_binding(self):
        # Compatible so existe no driver: nenhum DTS/binding o
        # descreve, entao nada probeia; criar no exige lane com
        # binding proprio (MFD e additionalProperties: false).
        self.assertIn('"mediatek,mt6363-charger"', SRC)
        for base in ("arch/arm64/boot/dts", "Documentation/devicetree"):
            for p in (ROOT / base).rglob("*"):
                if p.is_file():
                    self.assertNotIn("mt6363-charger", p.read_text(
                        errors="ignore"), str(p))
        binding = (ROOT / "Documentation/devicetree/bindings/mfd/"
                   "mediatek,mt6363.yaml").read_text()
        self.assertIn("additionalProperties: false", binding)
        self.assertIn('"regulators@30":', binding)

    def test_gate_tabela_verdade_host(self):
        harness = r"""
#include <errno.h>
#include <stdio.h>
#include "mt6363-charger-gate.h"
int main(void) {
    int fails = 0;
    if (mt6363_charger_gate(NULL) != -ENODEV) fails++;
    for (int n = 0; n < 2; n++)
    for (int p = 0; p < 2; p++)
    for (int l = 0; l < 2; l++) {
        struct mt6363_charger_gate_in in = { n, p, l };
        int want = !n || !p ? -ENODEV : !l ? -EOPNOTSUPP : 0;
        int got = mt6363_charger_gate(&in);
        if (got != want) {
            printf("FAIL n=%d p=%d l=%d got=%d want=%d\n",
                   n, p, l, got, want);
            fails++;
        }
    }
    printf(fails ? "GATE FAIL %d\n" : "GATE PASS 9/9\n", fails);
    return fails != 0;
}
"""
        with tempfile.TemporaryDirectory() as td:
            td = pathlib.Path(td)
            (td / "h.c").write_text(harness)
            r = subprocess.run(
                ["cc", "-std=c11", "-Wall", "-Wextra", "-Werror",
                 f"-I{PS}", str(td / "h.c"), "-o", str(td / "h")],
                capture_output=True, text=True, timeout=30)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            r = subprocess.run([str(td / "h")], capture_output=True,
                               text=True, timeout=30)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("GATE PASS 9/9", r.stdout)

    def test_mutantes_reprovam(self):
        base = configs()
        muts = [
            ("limits validados", SRC.replace(
                ".limits_validated = 0", ".limits_validated = 1"),
             KCONFIG, MAKEFILE, base),
            ("set_property injetado", SRC + "\n.set_property = x,\n",
             KCONFIG, MAKEFILE, base),
            ("regmap_write injetado", SRC + "\nregmap_write(r, 0, 1);\n",
             KCONFIG, MAKEFILE, base),
            ("gate removido", SRC.replace("mt6363_charger_gate(&in)", "0"),
             KCONFIG, MAKEFILE, base),
            ("makefile esvaziado", SRC, KCONFIG, "", base),
            ("kconfig sem depends", SRC,
             KCONFIG.replace("depends on POWER_SUPPLY && OF", ""),
             MAKEFILE, base),
        ]
        for cfg_name in base:
            flipped = dict(base)
            flipped[cfg_name] = base[cfg_name].replace(
                PIN, "CONFIG_CHARGER_MT6363_RODIN=m")
            muts.append((f"pin ligado {cfg_name}", SRC, KCONFIG,
                         MAKEFILE, flipped))
            dropped = dict(base)
            dropped[cfg_name] = base[cfg_name].replace(PIN + "\n", "")
            muts.append((f"pin removido {cfg_name}", SRC, KCONFIG,
                         MAKEFILE, dropped))
        for name, src, kc, mk, cfgs in muts:
            with self.subTest(mutante=name):
                self.assertNotEqual(violations(src, kc, mk, cfgs), [],
                                    name)


if __name__ == "__main__":
    unittest.main()
