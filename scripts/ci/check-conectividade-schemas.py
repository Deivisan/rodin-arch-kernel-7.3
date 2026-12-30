#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Fail-closed shape+coverage checker for the conectividade cluster
bindings (audio already covered by mediatek,mt6899-audio.yaml; this
covers modem/wifi-bt/gnss/nfc/fingerprint/sensores).

Every schema must: parse as YAML, carry $id matching its path,
maintainers/title/required, status const disabled, strong closure
(unevaluatedProperties: false, never additionalProperties-only),
examples with compatible + disabled and no "okay" anywhere, and an
exact compatible set. With --dts-dir, every cluster node property in
the DTS must be declared in its schema (an undeclared arming
property such as clocks/power-domains/dmas/pinctrl-0/*-supply is a
FAIL naming the node), and every cluster compatible must be covered.
HW=0, NAO-FLASHABLE. No playback property is ever accepted.
"""
import argparse
import re
import sys
from pathlib import Path

import yaml

# repo-relative binding path -> exact compatible set it must cover
EXPECTED = {
    # Donos ondas34 (dedupe fase B: nao duplicar schema do cluster).
    "net/wireless/mediatek,mt6899-consys.yaml": {
        "mediatek,mt6899-consys", "mediatek,wifi", "mediatek,connfem",
    },
    "bluetooth/mediatek,mt6899-bt.yaml": {"mediatek,bt"},
    "soc/mediatek,mt6899-ccci.yaml": {
        "mediatek,mddriver", "mediatek,ccci_ccif", "mediatek,dpmaif",
        "mediatek,dpmaif-resv-cache-mem",
        "mediatek,dpmaif-resv-nocache-mem",
    },
    "nfc/qcom,nq-nci.yaml": {"qcom,nq-nci"},
    "nfc/nxp,p61.yaml": {"nxp,p61"},
    "input/xiaomi,xiaomi-fp.yaml": {"xiaomi,xiaomi-fp"},
    "input/mediatek,goodix-fp.yaml": {"mediatek,goodix-fp"},
    "remoteproc/mediatek,mt6899-scp.yaml": {"mediatek,mt6899-scp"},
    "iio/mediatek,mt6899-sensorhub.yaml": {"mediatek,mt6899-sensorhub"},
    # Novos da fase B.
    "leds/awinic,aw21024_led.yaml": {"awinic,aw21024_led"},
    "pwm/mediatek,irtx-pwm.yaml": {"mediatek,irtx-pwm"},
}

# DTS label -> binding file; props are extracted from the node body.
NODES = {
    "consys": "net/wireless/mediatek,mt6899-consys.yaml",
    "wifi": "net/wireless/mediatek,mt6899-consys.yaml",
    "connfem": "net/wireless/mediatek,mt6899-consys.yaml",
    "bt": "bluetooth/mediatek,mt6899-bt.yaml",
    "mddriver": "soc/mediatek,mt6899-ccci.yaml",
    "ccifdriver": "soc/mediatek,mt6899-ccci.yaml",
    "dpmaif": "soc/mediatek,mt6899-ccci.yaml",
    "dpmaif_resv_cache_mem": "soc/mediatek,mt6899-ccci.yaml",
    "dpmaif_resv_nocache_mem": "soc/mediatek,mt6899-ccci.yaml",
    "nfc_nxp": "nfc/qcom,nq-nci.yaml",
    "ese_p61": "nfc/nxp,p61.yaml",
    "xiaomi_fingerprint": "input/xiaomi,xiaomi-fp.yaml",
    "goodix_fp": "input/mediatek,goodix-fp.yaml",
    "scp": "remoteproc/mediatek,mt6899-scp.yaml",
    "sensorhub": "iio/mediatek,mt6899-sensorhub.yaml",
    "aw21024_led": "leds/awinic,aw21024_led.yaml",
    "irtx_pwm": "pwm/mediatek,irtx-pwm.yaml",
}

ARMING = re.compile(
    r"^(clocks|clock-names|power-domains|dmas|dma-names|pinctrl-\d+|"
    r"pinctrl-names|.*-supply|.*-gpios?|dai-link|audio-routing|"
    r"firmware-name|memory-region)$")


def compat_set(schema):
    vals = set()
    def walk(node):
        if isinstance(node, dict):
            comp = node.get("compatible")
            if isinstance(comp, dict):
                if "const" in comp:
                    vals.add(comp["const"])
                vals.update(comp.get("enum", []))
                items = comp.get("items")
                if isinstance(items, dict):
                    items = [items]
                if isinstance(items, list):
                    for it in items:
                        if isinstance(it, dict):
                            if "const" in it:
                                vals.add(it["const"])
                            vals.update(it.get("enum", []))
            for k, v in node.items():
                if k != "examples":
                    walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)
    walk(schema)
    return vals


def check_schema(path, rel):
    errs = []
    text = path.read_text()
    try:
        schema = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        return [f"{rel}: YAML invalido: {exc}"], None
    want_id = f"http://devicetree.org/schemas/{rel}#"
    if schema.get("$id") != want_id:
        errs.append(f"{rel}: $id {schema.get('$id')!r} != {want_id!r}")
    for key in ("$schema", "title", "maintainers", "required",
                "properties", "examples"):
        if key not in schema:
            errs.append(f"{rel}: falta {key}")
    if schema.get("unevaluatedProperties") is not False:
        errs.append(f"{rel}: fechamento fraco/aberto "
                    "(exige unevaluatedProperties: false)")
    status = schema.get("properties", {}).get("status", {})
    if status.get("const") != "disabled":
        errs.append(f"{rel}: status nao e const disabled")
    got = compat_set(schema)
    if got != EXPECTED[rel]:
        errs.append(f"{rel}: compatibles {sorted(got)} != "
                    f"{sorted(EXPECTED[rel])}")
    for prop in schema.get("properties", {}):
        if ARMING.match(prop):
            errs.append(f"{rel}: propriedade que arma '{prop}' no schema")
    examples = schema.get("examples") or []
    joined = "\n".join(str(e) for e in examples)
    if "compatible" not in joined or 'status = "disabled"' not in joined:
        errs.append(f"{rel}: examples sem compatible/disabled")
    if '"okay"' in joined:
        errs.append(f"{rel}: example com status okay (disabled-only)")
    return errs, schema


def node_body(dts_text, label):
    m = re.search(rf"\b{re.escape(label)}:\s*[\w@.-]+\s*\{{", dts_text)
    if not m:
        return None
    depth, i = 1, m.end()
    while i < len(dts_text) and depth:
        depth += {"{": 1, "}": -1}.get(dts_text[i], 0)
        i += 1
    return dts_text[m.end():i - 1]


def top_props(body):
    """Property names at depth 0 of a node body (children skipped)."""
    body = re.sub(r"/\*.*?\*/", "", body, flags=re.S)
    body = re.sub(r"//[^\n]*", "", body)
    props, depth, buf = set(), 0, ""
    for ch in body:
        if ch == "{":
            depth += 1
            buf = ""
        elif ch == "}":
            depth -= 1
            buf = ""
        elif depth == 0:
            buf += ch
            if ch == ";":
                m = re.match(r"\s*([\w#,-]+)\s*(=|;)", buf)
                if m:
                    props.add(m.group(1))
                buf = ""
    return props


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bindings-dir", required=True,
                    help="Documentation/devicetree/bindings")
    ap.add_argument("--dts-dir",
                    help="dir com os .dtsi/.dts do cluster (opcional)")
    args = ap.parse_args()
    base = Path(args.bindings_dir)
    errs, schemas = [], {}
    for rel in EXPECTED:
        path = base / rel
        if not path.is_file():
            errs.append(f"{rel}: arquivo ausente")
            continue
        e, schema = check_schema(path, rel)
        errs += e
        if schema:
            schemas[rel] = schema
    covered = set().union(*EXPECTED.values())
    if args.dts_dir:
        text = ""
        for f in sorted(Path(args.dts_dir).glob("*.dts*")):
            text += f.read_text() + "\n"
        for label, rel in NODES.items():
            body = node_body(text, label)
            if body is None:
                errs.append(f"DTS: no '{label}' nao encontrado")
                continue
            if 'status = "disabled"' not in body.split("{")[0]:
                errs.append(f"DTS {label}: sem status disabled no no")
            declared = set()
            def collect_props(node):
                if isinstance(node, dict):
                    declared.update(node.get("properties", {}))
                    for k, v in node.items():
                        if k != "examples":
                            collect_props(v)
                elif isinstance(node, list):
                    for v in node:
                        collect_props(v)
            collect_props(schemas.get(rel, {}))
            for prop in sorted(top_props(body) - declared):
                errs.append(f"DTS {label}: propriedade nao declarada "
                            f"'{prop}' (schema {rel})")
            for prop in sorted(top_props(body)):
                if ARMING.match(prop):
                    errs.append(f"DTS {label}: propriedade que arma "
                                f"'{prop}'")
        print(f"cobertura cluster: {len(covered)} compatibles novos "
              f"em {len(EXPECTED)} schemas; nos DTS conferidos: "
              f"{len(NODES)}")
    if errs:
        print("FAIL conectividade schemas:")
        for e in errs:
            print(f"  - {e}")
        return 1
    print(f"PASS conectividade schemas: {len(EXPECTED)} schemas, "
          f"{len(covered)} compatibles, disabled-only, fechamento forte")
    return 0


if __name__ == "__main__":
    sys.exit(main())
