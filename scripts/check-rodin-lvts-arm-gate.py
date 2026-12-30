#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""LVTS trip/cooling arming gate: fail-closed checker. HW=0.

Proves, against the real tree, that LVTS without proven
calibration arms nothing: the arming gate returns
-EOPNOTSUPP with no success path, probe consults it and
still refuses, no thermal zone/cooling device is
registered, the binding stays closed
(unevaluatedProperties: false, status pinned disabled, no
provider/cooling properties -- so it needs no entry in
dt-binding-exceptions.txt), and the subsystem doc keeps
its three ledger references.  Any flip fails by name.

Anti-decoy: required/forbidden tokens are matched on code
with block/line comments and string literals stripped, so
a token parked in a comment or string neither satisfies a
requirement nor hides one.  Every assignment/mutation of
trip_armed/cooling_armed anywhere in the arm header, the
driver or the sibling LVTS headers must be exactly
"= false" (no-space "=true", "= 1", "= !false", "|=",
designated initialisers and helpers outside arm_gate all
fail), and every return in arm_gate must be exactly
-EINVAL or -EOPNOTSUPP ("return (0);" fails).  Thermal
registration is matched generically (any *thermal*_register(
call, e.g. thermal_zone_of_sensor_register(), not a substring
denylist of two names), plus any devm_thermal use.
"""
import argparse
import pathlib
import re
import sys

ARM = "drivers/thermal/mt6899-lvts-arm.h"
DRIVER = "drivers/thermal/mt6899-lvts.c"
BINDING = ("Documentation/devicetree/bindings/thermal/"
           "mediatek,mt6899-lvts.yaml")
DOC = "docs/subsystems/termica-lvts.md"
EXCEPTIONS = "scripts/ci/dt-binding-exceptions.txt"


def strip_code(text, strings=True):
    """Strip /* */, // and (optionally) string/char literals.

    Single pass, so a comment marker inside a string and a
    quote inside a comment are both handled.  Stripped
    literals become "" / '' so surrounding syntax stays.
    """
    out, i, n = [], 0, len(text)
    while i < n:
        two = text[i:i + 2]
        if two == "/*":
            j = text.find("*/", i + 2)
            i = n if j < 0 else j + 2
            out.append(" ")
        elif two == "//":
            j = text.find("\n", i)
            i = n if j < 0 else j
        elif text[i] in "\"'":
            quote, j = text[i], i + 1
            while j < n:
                if text[j] == "\\":
                    j += 2
                    continue
                if text[j] == quote or text[j] == "\n":
                    break
                j += 1
            if strings:
                out.append(quote * 2)
            else:
                out.append(text[i:j + 1])
            i = j + 1
        else:
            out.append(text[i])
            i += 1
    return "".join(out)


ARMED_RE = re.compile(
    r"\b(trip_armed|cooling_armed)\s*"
    r"(\+\+|--|\+=|-=|\|=|&=|\^=|<<=|>>=|=(?!=))"
    r"\s*([^;,}]*)")


def check_armed(code, where, problems):
    """Only 'field = false' may touch trip/cooling state."""
    seen_false = set()
    for field, op, rhs in ARMED_RE.findall(code):
        if op == "=" and rhs.strip() == "false":
            seen_false.add(field)
        else:
            problems.append(
                f"{where}: {field} armado/mutado sem "
                f"calibracao provada ({op} {rhs.strip()})")
    if re.search(r"\b(memset|memcpy)\s*\(", code):
        problems.append(f"{where}: memset/memcpy pode armar "
                        "estado sem atribuicao nomeada")
    return seen_false


# Generico de proposito: thermal_zone_device_register,
# thermal_cooling_device_register, thermal_zone_of_sensor_register,
# devm_thermal_zone_of_sensor_register etc. -- denylist de substrings
# deixava passar qualquer variante nao listada.
THERMAL_REGISTER_RE = re.compile(r"\b\w*thermal\w*_register\s*\(")


def check_no_thermal_register(code, where, problems):
    for nome in sorted(set(THERMAL_REGISTER_RE.findall(code))):
        problems.append(f"{where}: registro termico sem calibracao: "
                        f"{nome.strip()}")
    if "devm_thermal" in code:
        problems.append(f"{where}: registro termico sem calibracao: "
                        "devm_thermal")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(
        pathlib.Path(__file__).resolve().parent.parent))
    args = ap.parse_args(argv)
    root = pathlib.Path(args.root)
    problems = []

    def read(rel):
        p = root / rel
        if not p.is_file():
            problems.append(f"ausente: {rel}")
            return ""
        return p.read_text()

    arm = read(ARM)
    arm_code = strip_code(arm)
    # Arming function slice: no success, no arming, EOPNOTSUPP.
    m = re.search(r"mt6899_lvts_arm_gate\(.*?\n\}\n", arm_code,
                  flags=re.S)
    if not m:
        problems.append("arm_gate nao encontrada")
    else:
        body = m.group(0)
        returns = [r.strip() for r in
                   re.findall(r"\breturn\b([^;]*);", body)]
        if "-EOPNOTSUPP" not in returns:
            problems.append("arm_gate sem -EOPNOTSUPP")
        for ret in returns:
            if ret not in ("-EINVAL", "-EOPNOTSUPP"):
                problems.append(
                    f"arm_gate return nao-recusa: {ret!r} "
                    "(sem calibracao = sem sucesso)")
        forced = check_armed(body, "arm_gate", problems)
        if forced != {"trip_armed", "cooling_armed"}:
            problems.append("arm_gate nao forca estado desarmado")
        if "req->channel >= MT6899_LVTS_ARM_NUM_CHANNELS" \
                not in body:
            problems.append("arm_gate sem limite de canal 29")
    if re.search(r"arm_coef\s+\w+\s*(\[\w*\])?\s*=\s*\{", arm_code):
        problems.append("instancia de coeficiente inventada")
    if "*saturated = true;" not in arm_code:
        problems.append("conversao saturante sem flag")
    if "raw > coef->raw_max" not in arm_code or \
            "raw < coef->raw_min" not in arm_code:
        problems.append("conversao sem limites de raw")
    check_no_thermal_register(arm_code, "arm header", problems)
    # Helper/macro fora de arm_gate tambem arma: varrer o
    # header inteiro e os headers LVTS irmaos (se presentes;
    # ausencia deles e cobrada por outros checkers).
    check_armed(arm_code, ARM, problems)
    for rel in ("drivers/thermal/mt6899-lvts.h",
                "drivers/thermal/mt6899-lvts-calib.h",
                "drivers/thermal/mt6899-lvts-convert.h",
                "drivers/thermal/mt6899-lvts-gate.h"):
        sibling = root / rel
        if not sibling.is_file():
            continue
        code = strip_code(sibling.read_text())
        check_armed(code, rel, problems)
        check_no_thermal_register(code, rel, problems)

    driver_text = read(DRIVER)
    driver = strip_code(driver_text, strings=False)
    driver_code = strip_code(driver_text)
    check_armed(driver_code, DRIVER, problems)
    if '#include "mt6899-lvts-arm.h"' not in driver:
        problems.append("probe nao inclui mt6899-lvts-arm.h")
    if "mt6899_lvts_arm_gate(" not in driver:
        problems.append("probe nao consulta arm_gate")
    if "arm_gate" not in driver or "return -ENODEV;" not in driver:
        problems.append("probe sem recusa -ENODEV")
    check_no_thermal_register(driver_code, "driver", problems)
    if 'status = "okay"' in driver:
        problems.append('driver arma/registra: status = "okay"')

    binding = read(BINDING)
    if "unevaluatedProperties: false" not in binding:
        problems.append("binding sem unevaluatedProperties: false")
    if "additionalProperties" in binding.split("description:")[0] or \
            re.search(r"^additionalProperties:", binding, re.M):
        problems.append("binding com additionalProperties (fraco)")
    if not re.search(r"status:\s*\n\s+const: disabled", binding):
        problems.append("binding status nao fixado disabled")
    props = binding.split("properties:", 1)[-1] \
        .split("required:", 1)[0]
    # Denylist na forma do meta-schema: prop false explicita
    # (propertyNames nao e keyword de topo do binding).
    # Definir sem ser false = descrever provider sem prova.
    for bad in ("clocks", "clock-names", "resets",
                "reset-names", "power-domains", "nvmem-cells",
                "nvmem-cell-names", "cooling-maps",
                '"#cooling-cells"'):
        if not re.search(rf"^  {re.escape(bad)}: false$",
                         props, re.M):
            problems.append(f"binding sem {bad}: false "
                            "(denylist fail-closed)")
    if "propertyNames:" in binding:
        problems.append("binding com propertyNames "
                        "(invalido no meta-schema)")

    exceptions = read(EXCEPTIONS)
    if "mt6899-lvts" in exceptions:
        problems.append("lvts em dt-binding-exceptions (obsoleta)")

    doc = read(DOC)
    for ref in ("mediatek,mt6899-lvts",
                "# CONFIG_MTK_MT6899_LVTS_THERMAL is not set",
                "tests/test_lvts_mt6899.py",
                "mt6899-lvts-arm.h", "-EOPNOTSUPP"):
        if ref not in doc:
            problems.append(f"doc sem referencia: {ref}")
    if re.search(r"CONFIG_MTK_MT6899_LVTS_THERMAL=[ym]\b", doc):
        problems.append("doc liga CONFIG_MTK_MT6899_LVTS_THERMAL")
    if "NAO-FLASHABLE" not in doc or "HW=0" not in doc:
        problems.append("doc sem NAO-FLASHABLE/HW=0")

    if problems:
        for p in dict.fromkeys(problems):
            print(f"FAIL {p}", file=sys.stderr)
        return 1
    print("lvts-arm-gate: OK (sem calibracao = -EOPNOTSUPP, "
          "trip/cooling desarmados, binding fechado)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
