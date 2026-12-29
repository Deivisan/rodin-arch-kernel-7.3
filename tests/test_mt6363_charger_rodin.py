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
Noite-0400 lane01: provider nao e qualquer pai com drvdata --
gate exige pai compatible "mediatek,mt6363" (const do binding
mfd/mediatek,mt6363.yaml) E pai disponivel (main-pmic@4 segue
status="disabled" em mt6899-mt6363.dtsi, binding pina disabled);
override pos-init (in.limits_validated = 1 etc.), hardcode = 1
nos campos do gate e probe retornando 0 reprovam.
Sem flash/reboot/UFS/DL0; NAO-FLASHABLE.
"""
import pathlib
import re
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
PS = ROOT / "drivers/power/supply"
SRC = (PS / "mt6363-charger-rodin.c").read_text()
GATE = PS / "mt6363-charger-gate.h"
GATE_TEXT = GATE.read_text()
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

GATE_FIELDS = ("node_available", "has_provider",
               "provider_compatible_ok", "provider_available",
               "limits_validated")


def violations(src, kconfig, makefile, configs, gate=GATE_TEXT):
    bad = [t for t in FORBIDDEN if t in src]
    if ".limits_validated = 0" not in src:
        bad.append("limits-validated-nao-zero")
    if "mt6363_charger_gate(&in)" not in src:
        bad.append("gate-removido")
    if "return -ENODATA;" not in src:
        bad.append("get-property-inventa-valor")
    # Provider pinado no pai real: compatible const do binding
    # MFD + pai disponivel, derivados do DT, nunca constantes.
    if 'of_device_is_compatible(parent->of_node,' not in src \
            or '"mediatek,mt6363")' not in src:
        bad.append("provider-sem-pin-compatible-mt6363")
    if "of_device_is_available(parent->of_node)" not in src:
        bad.append("provider-sem-pin-pai-disponivel")
    for field in GATE_FIELDS:
        if re.search(r"\." + field + r"\s*=\s*1\b", src):
            bad.append(f"gate-campo-hardcoded-1:{field}")
        if re.search(r"\bin\." + field + r"\s*=", src):
            bad.append(f"gate-campo-override-pos-init:{field}")
    # Probe nunca sucede nesta lane: sem return 0, e o caminho
    # pos-gate segue recusando com -EOPNOTSUPP.
    if "return 0;" in src:
        bad.append("probe-retorna-sucesso")
    if "return -EOPNOTSUPP;" not in src:
        bad.append("probe-sem-recusa-pos-gate")
    # Gate: cada campo novo reprova com -ENODEV, na ordem.
    for field in ("provider_compatible_ok", "provider_available"):
        if not re.search(r"if \(!in->" + field + r"\)\s*\n\s*"
                         r"return -MT6363_ENODEV;", gate):
            bad.append(f"gate-sem-check:{field}")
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
        # Nenhum no DTS descreve o charger: nada probeia. O
        # binding proprio (bindings-defconfig) so registra o
        # contrato disabled-only; criar no exige prova+OK.
        self.assertIn('"mediatek,mt6363-charger"', SRC)
        for p in (ROOT / "arch/arm64/boot/dts").rglob("*"):
            if p.is_file():
                self.assertNotIn("mt6363-charger", p.read_text(
                    errors="ignore"), str(p))
        charger_binding = (
            ROOT / "Documentation/devicetree/bindings/power/supply/"
            "mediatek,mt6363-charger.yaml").read_text()
        self.assertIn("const: mediatek,mt6363-charger",
                      charger_binding)
        self.assertIn("const: disabled", charger_binding)
        binding = (ROOT / "Documentation/devicetree/bindings/mfd/"
                   "mediatek,mt6363.yaml").read_text()
        self.assertIn("unevaluatedProperties: false", binding)
        self.assertIn('"regulators@30":', binding)
        # Pin que o gate espelha: status const disabled no pai.
        self.assertIn("const: disabled", binding)
        self.assertIn("const: mediatek,mt6363", binding)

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
    for (int c = 0; c < 2; c++)
    for (int a = 0; a < 2; a++)
    for (int l = 0; l < 2; l++) {
        struct mt6363_charger_gate_in in = { n, p, c, a, 0, l };
        int want = !n || !p || !c || !a ? -ENODEV
                   : !l ? -EOPNOTSUPP : 0;
        int got = mt6363_charger_gate(&in);
        if (got != want) {
            printf("FAIL n=%d p=%d c=%d a=%d l=%d got=%d want=%d\n",
                   n, p, c, a, l, got, want);
            fails++;
        }
    }
    printf(fails ? "GATE FAIL %d\n" : "GATE PASS 33/33\n", fails);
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
            self.assertIn("GATE PASS 33/33", r.stdout)

    def test_mutantes_reprovam(self):
        base = configs()
        muts = [
            ("limits validados", SRC.replace(
                ".limits_validated = 0", ".limits_validated = 1"),
             KCONFIG, MAKEFILE, base, GATE_TEXT),
            ("set_property injetado", SRC + "\n.set_property = x,\n",
             KCONFIG, MAKEFILE, base, GATE_TEXT),
            ("regmap_write injetado", SRC + "\nregmap_write(r, 0, 1);\n",
             KCONFIG, MAKEFILE, base, GATE_TEXT),
            ("gate removido", SRC.replace("mt6363_charger_gate(&in)", "0"),
             KCONFIG, MAKEFILE, base, GATE_TEXT),
            ("makefile esvaziado", SRC, KCONFIG, "", base, GATE_TEXT),
            ("kconfig sem depends", SRC,
             KCONFIG.replace("depends on POWER_SUPPLY && OF", ""),
             MAKEFILE, base, GATE_TEXT),
            ("provider compat hardcoded", SRC.replace(
                ".provider_compatible_ok = parent",
                ".provider_compatible_ok = 1 && parent"),
             KCONFIG, MAKEFILE, base, GATE_TEXT),
            ("provider disponivel hardcoded", SRC.replace(
                ".provider_available = parent",
                ".provider_available = 1 && parent"),
             KCONFIG, MAKEFILE, base, GATE_TEXT),
            ("limits override pos-init",
             SRC + "\n\tin.limits_validated = 1;\n",
             KCONFIG, MAKEFILE, base, GATE_TEXT),
            ("provider override pos-init",
             SRC + "\n\tin.provider_available = 1;\n",
             KCONFIG, MAKEFILE, base, GATE_TEXT),
            ("compatible do pai trocado p/ mt6375", SRC.replace(
                '"mediatek,mt6363")', '"mediatek,mt6375")'),
             KCONFIG, MAKEFILE, base, GATE_TEXT),
            ("pin pai disponivel removido", SRC.replace(
                "of_device_is_available(parent->of_node)",
                "of_device_is_available(dev->of_node)"),
             KCONFIG, MAKEFILE, base, GATE_TEXT),
            ("probe retorna sucesso", SRC.replace(
                "return -EOPNOTSUPP;", "return 0;"),
             KCONFIG, MAKEFILE, base, GATE_TEXT),
            ("gate sem check compatible", SRC, KCONFIG, MAKEFILE, base,
             GATE_TEXT.replace("!in->provider_compatible_ok", "0")),
            ("gate sem check pai disponivel", SRC, KCONFIG, MAKEFILE,
             base, GATE_TEXT.replace("!in->provider_available", "0")),
        ]
        for cfg_name in base:
            flipped = dict(base)
            flipped[cfg_name] = base[cfg_name].replace(
                PIN, "CONFIG_CHARGER_MT6363_RODIN=m")
            muts.append((f"pin ligado {cfg_name}", SRC, KCONFIG,
                         MAKEFILE, flipped, GATE_TEXT))
            dropped = dict(base)
            dropped[cfg_name] = base[cfg_name].replace(PIN + "\n", "")
            muts.append((f"pin removido {cfg_name}", SRC, KCONFIG,
                         MAKEFILE, dropped, GATE_TEXT))
        for name, src, kc, mk, cfgs, gate in muts:
            with self.subTest(mutante=name):
                self.assertNotEqual(
                    violations(src, kc, mk, cfgs, gate), [], name)


if __name__ == "__main__":
    unittest.main()
