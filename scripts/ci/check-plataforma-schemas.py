#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""dt-binding fase B (cluster plataforma): schemas disabled-only.

NAO-FLASHABLE, HW=0. Os 7 schemas novos (mmc, charge pumps,
charger-onda5, wdt, raiz xiaomi,rodin, mkp) sao fail-closed:
unevaluatedProperties:false, status const disabled + required
(exceto raiz, sem status), examples disabled sem okay,
compatibles exatos. Dedupe fase B: xsphy/mt6375/mt6375-chg/
mt6375-gauge/cpufreq-hybrid+fdvfs/dpmaif-resv ja tem dono
ondas34 e mediatek,mt6363-regulator e upstream v7.3 -- nenhum
ganha copia local aqui (colidiria no overlay da fase B).
"""
import argparse
import pathlib
import sys

import yaml

SCHEMAS = {
    "mmc/mediatek,mt6899-mmc.yaml": {"mediatek,mt6899-mmc"},
    "power/supply/ti,bq25985.yaml": {"ti,bq25985"},
    "power/supply/sc,sc858x-standalone.yaml": {"sc,sc858x-standalone"},
    "power/supply/rodin,charger-onda5-disabled.yaml":
        {"rodin,charger-onda5-disabled"},
    "watchdog/mediatek,mt6899-wdt.yaml": {
        "mediatek,mt6899-wdt", "mediatek,mt6589-wdt", "syscon",
        "simple-mfd"},
    "arm/xiaomi,rodin.yaml": {"xiaomi,rodin", "mediatek,mt6899"},
    "reserved-memory/mkp-kernel-protection.yaml":
        {"mkp-kernel-protection"},
}
SEM_STATUS = {"arm/xiaomi,rodin.yaml"}


def compat_set(schema):
    vals = set()
    def walk(node):
        if isinstance(node, dict):
            comp = node.get("compatible")
            if isinstance(comp, dict):
                if "const" in comp:
                    vals.add(comp["const"])
                vals.update(comp.get("enum", []))
                for item in comp.get("items", []):
                    if isinstance(item, dict) and "const" in item:
                        vals.add(item["const"])
            for k, v in node.items():
                if k != "examples":
                    walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)
    walk(schema)
    return vals


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--bindings-dir",
                    default="Documentation/devicetree/bindings")
    args = ap.parse_args(argv)
    root = pathlib.Path(args.bindings_dir)
    problems = []
    for rel, want in sorted(SCHEMAS.items()):
        path = root / rel
        if not path.is_file():
            problems.append(f"{rel}: schema ausente")
            continue
        try:
            data = yaml.safe_load(path.read_text())
        except Exception as e:
            problems.append(f"{rel}: parse YAML: {e}")
            continue
        if data.get("$id") != f"http://devicetree.org/schemas/{rel}#":
            problems.append(f"{rel}: $id != caminho")
        if data.get("unevaluatedProperties") is not False:
            problems.append(f"{rel}: unevaluatedProperties != false")
        required = set(data.get("required") or [])
        if "compatible" not in required:
            problems.append(f"{rel}: compatible fora de required")
        if rel not in SEM_STATUS:
            status = (data.get("properties") or {}).get("status") or {}
            if status.get("const") != "disabled":
                problems.append(f"{rel}: status nao e const disabled")
            if "status" not in required:
                problems.append(f"{rel}: status fora de required")
        got = compat_set(data)
        if got != want:
            problems.append(f"{rel}: compatibles {sorted(got)} != "
                            f"{sorted(want)}")
        examples = "\n".join(str(e) for e in data.get("examples") or [])
        if "compatible" not in examples or '"okay"' in examples:
            problems.append(f"{rel}: examples sem compatible ou com okay")
        if rel not in SEM_STATUS and 'status = "disabled"' not in examples:
            problems.append(f"{rel}: example sem status disabled")
    if problems:
        for p in problems:
            print(f"FAIL {p}", file=sys.stderr)
        return 1
    print(f"plataforma: {len(SCHEMAS)} schemas disabled-only OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
