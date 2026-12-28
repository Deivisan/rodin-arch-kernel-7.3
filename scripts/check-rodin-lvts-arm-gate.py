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


def strip_comments(text):
    return re.sub(r"/\*.*?\*/", "", text, flags=re.S)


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
    arm_code = strip_comments(arm)
    # Arming function slice: no success, no arming, EOPNOTSUPP.
    m = re.search(r"mt6899_lvts_arm_gate\(.*?\n\}\n", arm_code,
                  flags=re.S)
    if not m:
        problems.append("arm_gate nao encontrada")
    else:
        body = m.group(0)
        if "return -EOPNOTSUPP;" not in body:
            problems.append("arm_gate sem -EOPNOTSUPP")
        if re.search(r"return\s+0\s*;", body):
            problems.append("arm_gate com return 0 (sucesso)")
        if "trip_armed = true" in body or \
                "cooling_armed = true" in body:
            problems.append("arm_gate arma trip/cooling")
        if "state->trip_armed = false;" not in body or \
                "state->cooling_armed = false;" not in body:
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
    for bad in ("thermal_zone_device_register",
                "thermal_cooling_device_register",
                "devm_thermal"):
        if bad in arm_code:
            problems.append(f"registro termico no arm header: {bad}")

    driver = strip_comments(read(DRIVER))
    if '#include "mt6899-lvts-arm.h"' not in driver:
        problems.append("probe nao inclui mt6899-lvts-arm.h")
    if "mt6899_lvts_arm_gate(" not in driver:
        problems.append("probe nao consulta arm_gate")
    if "arm_gate" not in driver or "return -ENODEV;" not in driver:
        problems.append("probe sem recusa -ENODEV")
    for bad in ("thermal_zone_device_register",
                "thermal_cooling_device_register",
                "devm_thermal", "status = \"okay\""):
        if bad in driver:
            problems.append(f"driver arma/registra: {bad}")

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
        for p in problems:
            print(f"FAIL {p}", file=sys.stderr)
        return 1
    print("lvts-arm-gate: OK (sem calibracao = -EOPNOTSUPP, "
          "trip/cooling desarmados, binding fechado)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
