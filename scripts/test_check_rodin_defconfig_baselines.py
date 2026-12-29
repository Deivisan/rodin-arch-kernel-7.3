#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Mutantes do gate de baselines (em memoria, sem IO). HW=0.

Arvore sintetica minima consistente PASSA; cada mutante (header
claim, WLAN na allowlist, vendor sem pin, SENSORS divergente/
duplicado, HWSPINLOCK divergente/sem dono) tem de REPROVAR.
Uso: python3 scripts/test_check_rodin_defconfig_baselines.py
"""
import importlib.util
import pathlib
import sys

_spec = importlib.util.spec_from_file_location(
    "baselines",
    pathlib.Path(__file__).with_name(
        "check-rodin-defconfig-baselines.py"))
gate = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gate)

VENDORS = ["WLAN_VENDOR_ATH", "WLAN_VENDOR_MEDIATEK",
           "WLAN_VENDOR_MICROCHIP"]
SENSORS = ["SENSORS_CROS_EC", "SENSORS_ISL29018"]


def tree():
    pins = "".join(f"# CONFIG_{s} is not set\n"
                   for s in VENDORS + SENSORS)
    body = pins + "# CONFIG_CFG80211 is not set\n" \
                  "# CONFIG_HWSPINLOCK is not set\n"
    # 2 linhas de header claim + corpo; claim bate com o medido.
    header = "# seed, NAO e savedefconfig\n"
    defc = header + body
    defc = f"# defconfig ({len(defc.splitlines()) + 1} linhas)\n" + defc
    n_syms = len(gate.parse(defc))
    return {
        gate.DEFCONFIG: defc,
        gate.SEED: body,
        gate.CONNSYS: "".join(f"# CONFIG_{s} is not set\n"
                              for s in VENDORS),
        gate.HWMON_FRAG: "".join(f"# CONFIG_{s} is not set\n"
                                 for s in SENSORS),
        gate.HWSPIN_FRAG: "# sem provider\n# CONFIG_HWSPINLOCK is not set\n",
        gate.ALLOWLIST: "CONFIG_ARCH_MEDIATEK=y\n",
        gate.WIRELESS_CHECKER: "VENDORS = [" + ",".join(
            f'"{v}"' for v in VENDORS) + "]\n",
        gate.HWMON_CHECKER: "PINS = (" + ",".join(
            f'"{s}"' for s in SENSORS) + ")\n",
        gate.DOCS: f"**{len(defc.splitlines())} linhas,\n"
                   f"{n_syms} símbolos**, resolvido "
                   f"**1 `=y`, 0 `=m`**.\n",
    }


def mutant(name, fn, needle):
    texts = tree()
    fn(texts)
    findings = gate.audit_texts(texts)
    ok = any(needle in x for x in findings)
    print(f"{'PASS' if ok else 'FAIL'} mutante {name}: {findings}")
    return ok


def main():
    base = gate.audit_texts(tree())
    print(f"{'PASS' if not base else 'FAIL'} base sintetica: {base}")
    results = [not base]
    results.append(mutant(
        "header-claim",
        lambda t: t.__setitem__(
            gate.DEFCONFIG,
            t[gate.DEFCONFIG].replace(
                "seed, NAO e savedefconfig",
                "savedefconfig canonico, e seed")),
        "contraditorio"))
    results.append(mutant(
        "header-contagem",
        lambda t: t.__setitem__(
            gate.DEFCONFIG,
            t[gate.DEFCONFIG].replace("linhas)", "linhas) (9999 =y, 1 =m)")),
        "claim resolvido"))
    results.append(mutant(
        "wlan-allowlist",
        lambda t: t.__setitem__(
            gate.ALLOWLIST,
            t[gate.ALLOWLIST] + "CONFIG_WLAN=y\n"
                                "CONFIG_WLAN_VENDOR_NXP=y\n"),
        "WLAN"))
    results.append(mutant(
        "vendor-sem-pin-seed",
        lambda t: t.__setitem__(
            gate.SEED,
            t[gate.SEED].replace(
                "# CONFIG_WLAN_VENDOR_MICROCHIP is not set\n", "")),
        "WLAN_VENDOR_MICROCHIP"))
    results.append(mutant(
        "sensors-divergente",
        lambda t: t.__setitem__(
            gate.HWMON_FRAG,
            t[gate.HWMON_FRAG].replace(
                "# CONFIG_SENSORS_ISL29018 is not set\n", "")),
        "SENSORS divergente"))
    results.append(mutant(
        "sensors-duplicado",
        lambda t: t.__setitem__(
            gate.DEFCONFIG,
            t[gate.DEFCONFIG] + "# CONFIG_SENSORS_CROS_EC is not set\n"),
        "duplicado"))
    results.append(mutant(
        "hwspinlock-divergente",
        lambda t: t.__setitem__(
            gate.SEED,
            t[gate.SEED].replace("# CONFIG_HWSPINLOCK is not set",
                                 "CONFIG_HWSPINLOCK=y")),
        "HWSPINLOCK divergente"))
    results.append(mutant(
        "hwspinlock-sem-dono",
        lambda t: t.pop(gate.HWSPIN_FRAG),
        "sem fragmento dono"))
    results.append(mutant(
        "hwspinlock-allowlist-religa",
        lambda t: t.__setitem__(
            gate.ALLOWLIST,
            t[gate.ALLOWLIST] + "CONFIG_HWSPINLOCK=y\n"),
        "HWSPINLOCK divergente"))
    results.append(mutant(
        "docs-claim",
        lambda t: t.__setitem__(
            gate.DOCS, t[gate.DOCS].replace("símbolos", "símbolos")
            .replace("**1 `=y`", "**2589 `=y`")),
        "claim resolvido"))
    # Fio real (lane6): mutante sintetico nao basta -- o gate tem
    # de passar na arvore real, senao claim/baseline deriva invisivel.
    real = gate.audit_texts(gate.load(
        pathlib.Path(__file__).resolve().parent.parent))
    print(f"{'PASS' if not real else 'FAIL'} baselines arvore real: {real}")
    results.append(not real)
    print("PASS mutantes baselines" if all(results)
          else "FAIL mutantes baselines")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
