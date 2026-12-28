#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""dt-binding fase B (cluster providers): schemas disabled-only.

NAO-FLASHABLE, HW=0. Complementa check-binding-shape.py (fase A,
forma/conjunto) com o cluster providers que estava sem schema
local em 0fadc99: clocks (imp_iic_wrap x4), pinctrl
(mediatek,gpio), iommu (rv-apummu), spmi (mt6899-spmi) e i2c
vendor (mt6989-i2c). SPI provider (mt6899-spi) ja tinha schema;
fixed-clock e mediatek,mt6363-regulator sao upstream (v7.3) e
NAO ganham copia local (colidiria no overlay da fase B) -- aqui
so o inventario deles no DTS e pinado.

Fail-closed, sem skip silencioso:
  - os 5 schemas existem (4 novos + pinctrl dono do gpio), unevaluatedProperties:false,
    status const "disabled", status+compatible em required,
    examples com disabled e sem okay, compatibles exatos;
  - cada no provider no DTS alvo (mt6899*.dtsi + rodin.dts)
    existe na contagem exata e esta status="disabled";
  - regulators: conjunto regulator-compatible mt6363 (36) e
    mt6368 (23) exato, sem regulator-always-on/boot-on e sem
    *-supply; o unico nome de no mt6363 que o pattern upstream
    mediatek,mt6363-regulator.yaml (v7.3) nao casa fica
    pinado como gap conhecido (isink-load, sem descritor
    upstream; vio0p75/vrf0p9/vrf-io18 ja canonicos): gap maior
    ou menor reprova, p/ a correcao ser consciente;
  - pareamento por rail mt6363: no<->regulator-compatible<->
    regulator-name e modes/ramp/allow-set-load vendor exatos
    (conjunto so nao pega swap VBUCK7<->VRF09/VRFIO18, buck
    contra LDO divergentes em modes/ramp/allow-set-load);
  - override &spmi/&mt6363 em qualquer arquivo alvo: status
    presente tem que ser "disabled" e /delete-*/ reprova
    (parse_dts nao cria no p/ "&label {", entao flip/delete
    via override era invisivel p/ o NODE_COUNT da definicao);
  - fixed-clock (3 nos, relogio do console) NAO pode ganhar
    status="disabled": e o unico provider do cluster vivo.
"""
import argparse
import pathlib
import re
import sys

import yaml

SCHEMAS = {
    "clock/mediatek,mt6899-imp-iic-wrap.yaml": {
        "mediatek,mt6899-imp_iic_wrap_c",
        "mediatek,mt6899-imp_iic_wrap_s",
        "mediatek,mt6899-imp_iic_wrap_w",
        "mediatek,mt6899-imp_iic_wrap_n",
    },
    # dono ondas34: gpio e filho do pinctrl (dedupe fase B)
    "pinctrl/mediatek,mt6899-pinctrl.yaml": {
        "mediatek,mt6899-pinctrl", "mediatek,gpio"},
    "iommu/mediatek,rv-apummu-mt6899.yaml": {
        "mediatek,rv-apummu-mt6899"},
    "spmi/mediatek,mt6899-spmi.yaml": {"mediatek,mt6899-spmi"},
    "i2c/mediatek,mt6989-i2c.yaml": {"mediatek,mt6989-i2c"},
}
# nos esperados por compatible no DTS alvo
NODE_COUNT = {
    "mediatek,mt6899-imp_iic_wrap_c": 1,
    "mediatek,mt6899-imp_iic_wrap_s": 1,
    "mediatek,mt6899-imp_iic_wrap_w": 1,
    "mediatek,mt6899-imp_iic_wrap_n": 1,
    "mediatek,gpio": 1,
    "mediatek,rv-apummu-mt6899": 1,
    "mediatek,mt6899-spmi": 1,
    "mediatek,mt6989-i2c": 2,
}
MT6363_RAILS = {
    "VS2", "VBUCK1", "VBUCK2", "VBUCK3", "VBUCK4", "VBUCK5",
    "VBUCK6", "VBUCK7", "VS1", "VS3", "VSRAM_DIGRF",
    "VSRAM_MDFE", "VSRAM_MODEM", "VSRAM_CPUB", "VSRAM_CPUM",
    "VSRAM_CPUL", "VSRAM_APU", "VEMC", "VCN13", "VTREF18",
    "VAUX18", "VCN15", "VUFS18", "VIO18", "VM18", "VA15",
    "VRF18", "VRFIO18", "VIO075", "VUFS12", "VA12_1", "VA12_2",
    "VRF12", "VRF13", "VRF09", "isink_load",
}
MT6368_RAILS = {
    "VBUCK1", "VBUCK2", "VBUCK3", "VBUCK4", "VBUCK5", "VBUCK6",
    "VUSB", "VAUX18", "VRF13_AIF", "VRF18_AIF", "VANT18",
    "VIBR", "VIO28", "VFP", "VTP", "VMCH", "VMC", "VAUD18",
    "VCN33_1", "VCN33_2", "VEFUSE", "VMCH_EINT_HIGH",
    "VMCH_EINT_LOW",
}
# nomes de no mt6363 fora dos patternProperties upstream v7.3
MT6363_UPSTREAM_GAP = {"isink-load"}  # noite-0512/09: 4->1
UPSTREAM_PATTERNS = [
    r"^v(buck[1-7]|s[1-3])$", r"^va(12-1|12-2|15)$",
    r"^v(aux|m|rf-io|tref)18$", r"^v(cn13|cn15|emc)$",
    r"^vio(0p75|18)$", r"^vrf(0p9|12|13|18)$",
    r"^vsram-(apu|cpub|cpum|cpul|digrf|mdfe|modem)$",
    r"^vufs(12|18)$",
]
# Pareamento no -> regulator-compatible onde upper(no) nao basta
# (nomes canonicos upstream contra compatible vendor verbatim).
MT6363_NODE_COMPAT = {
    "vrf0p9": "VRF09", "vrf-io18": "VRFIO18",
    "vio0p75": "VIO075", "va12-1": "VA12_1", "va12-2": "VA12_2",
    "isink-load": "isink_load",
}
# regulator-enable-ramp-delay vendor != 180 (isink: sem ramp).
MT6363_RAMP = {
    "VBUCK2": 200, "VBUCK3": 200, "VBUCK4": 200, "VBUCK5": 200,
    "VBUCK6": 300, "VBUCK7": 300, "VEMC": 680, "VUFS18": 680,
    "VIO18": 680, "VTREF18": 240, "VAUX18": 240, "VM18": 280,
    "VUFS12": 280, "VIO075": 3000,
}
# Rails com regulator-allow-set-load no vendor (buck/vsram/
# vio075/isink nao tem; inventar/remover reprova).
MT6363_ALLOW_LOAD = {
    "VS2", "VS1", "VS3", "VEMC", "VCN13", "VTREF18", "VAUX18",
    "VCN15", "VUFS18", "VIO18", "VM18", "VA15", "VRF18",
    "VRFIO18", "VUFS12", "VA12_1", "VA12_2", "VRF12", "VRF13",
    "VRF09",
}


def mt6363_compat_of(node_name):
    if node_name in MT6363_NODE_COMPAT:
        return MT6363_NODE_COMPAT[node_name]
    if node_name.startswith("vsram-"):
        return "VSRAM_" + node_name[6:].upper()
    return node_name.upper()


def _const_enum(node, vals):
    if isinstance(node, dict):
        if "const" in node:
            vals.append(str(node["const"]))
        vals.extend(str(v) for v in node.get("enum", []))
        for v in node.values():
            _const_enum(v, vals)
    elif isinstance(node, list):
        for v in node:
            _const_enum(v, vals)


def collect_compatibles(node, vals):
    if isinstance(node, dict):
        if "compatible" in node:
            _const_enum(node["compatible"], vals)
        for k, v in node.items():
            if k != "compatible":
                collect_compatibles(v, vals)
    elif isinstance(node, list):
        for v in node:
            collect_compatibles(v, vals)


def check_schemas(bindings_dir, problems):
    root = pathlib.Path(bindings_dir)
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
        if data.get("unevaluatedProperties") is not False:
            problems.append(f"{rel}: unevaluatedProperties != false")
        status = (data.get("properties") or {}).get("status") or {}
        if status.get("const") != "disabled":
            problems.append(
                f"{rel}: status nao e const disabled ({status!r})")
        required = set(data.get("required") or [])
        for prop in ("compatible", "status"):
            if prop not in required:
                problems.append(f"{rel}: {prop} fora de required")
        vals = []
        collect_compatibles(
            {k: v for k, v in data.items() if k != "examples"}, vals)
        got = set(vals) - {"syscon"}
        if got != want:
            problems.append(
                f"{rel}: compatibles {sorted(got)} != "
                f"{sorted(want)}")
        ex = data.get("examples")
        txt = ex if isinstance(ex, str) else "\n".join(
            str(e) for e in (ex or []))
        if 'status = "disabled"' not in txt:
            problems.append(f"{rel}: example sem status disabled")
        if 'status = "okay"' in txt:
            problems.append(f"{rel}: example com status okay")


def parse_dts(text):
    """Nos {path, name, props{prop: valor-bruto}} por contagem
    de chaves; comentarios removidos, strings preservadas."""
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    nodes, stack = [], []
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("//"):
            continue
        m = re.match(r"(?:[\w-]+:\s*)?([\w@,.-]+)\s*\{$", line)
        if m and "=" not in line:
            node = {"name": m.group(1), "props": {},
                    "path": "/".join(
                        [n["name"] for n in stack] + [m.group(1)])}
            nodes.append(node)
            stack.append(node)
            continue
        if line.startswith("};"):
            if stack:
                stack.pop()
            continue
        if stack:
            m = re.match(r"([\w#,-]+)\s*(?:=\s*(.+?))?;$", line)
            if m:
                stack[-1]["props"][m.group(1)] = m.group(2) or ""
    return nodes


def first_compatible(node):
    m = re.search(r'"([^"]+)"', node["props"].get("compatible", ""))
    return m.group(1) if m else None


def check_dts(dts_dir, problems):
    root = pathlib.Path(dts_dir)
    files = sorted(root.glob("mt6899*.dtsi"))
    rodin = root / "mt6899-rodin.dts"
    if rodin.is_file():
        files.append(rodin)
    if not files:
        problems.append(f"dts-dir sem mt6899*.dtsi: {root}")
        return []
    nodes = []
    texts = {}
    for f in files:
        texts[f.name] = f.read_text(errors="strict")
        for node in parse_dts(texts[f.name]):
            node["file"] = f.name
            nodes.append(node)

    for compat, want in sorted(NODE_COUNT.items()):
        hits = [n for n in nodes if first_compatible(n) == compat]
        if len(hits) != want:
            problems.append(
                f"{compat}: {len(hits)} nos no DTS, esperado {want}")
        for n in hits:
            if n["props"].get("status") != '"disabled"':
                problems.append(
                    f"{compat} em {n['file']}:{n['path']}: "
                    f"status={n['props'].get('status')!r} "
                    f"(disabled-only)")

    # L9 G2: parse_dts e por linha (header "nome {" sozinho, prop
    # terminada na linha): no provider extra one-line ou em arquivo
    # fora do glob mt6899*.dtsi+rodin.dts era invisivel e o
    # NODE_COUNT seguia exato. Censo cru sobre TODOS *.dts* do dir:
    # ocorrencias de compatible="X" (1a string) == pin, sempre.
    raw_files = sorted(root.glob("*.dts")) + sorted(root.glob("*.dtsi"))
    for compat, want in sorted({**NODE_COUNT,
                                "fixed-clock": 3}.items()):
        pat = re.compile(r'(?<![-\w])compatible\s*=\s*"'
                         + re.escape(compat) + r'"')
        got = sum(len(pat.findall(re.sub(
            r"/\*.*?\*/", "", f.read_text(errors="strict"),
            flags=re.S))) for f in raw_files)
        if got != want:
            problems.append(
                f"{compat}: censo cru {got} ocorrencias em *.dts* "
                f"!= pin {want} (no extra one-line/fora do glob?)")

    fixed = [n for n in nodes if first_compatible(n) == "fixed-clock"]
    if len(fixed) != 3:
        problems.append(f"fixed-clock: {len(fixed)} nos, esperado 3")
    for n in fixed:
        if n["props"].get("status") == '"disabled"':
            problems.append(
                f"fixed-clock em {n['file']}:{n['path']} disabled "
                f"(relogio do console, schema upstream)")

    def rail_set(file_name):
        return {
            re.search(r'"([^"]+)"',
                      n["props"]["regulator-compatible"]).group(1)
            for n in nodes
            if n["file"] == file_name
            and "regulator-compatible" in n["props"]}

    got63 = rail_set("mt6899-mt6363.dtsi")
    if got63 != MT6363_RAILS:
        problems.append(
            f"mt6363 rails {sorted(got63)} != pinado "
            f"{sorted(MT6363_RAILS)}")
    got68 = rail_set("mt6899.dtsi")
    if got68 != MT6368_RAILS:
        problems.append(
            f"mt6368 rails {sorted(got68)} != pinado "
            f"{sorted(MT6368_RAILS)}")
    for n in nodes:
        if "regulator-compatible" not in n["props"]:
            continue
        for prop in n["props"]:
            if prop in ("regulator-always-on", "regulator-boot-on") \
                    or prop.endswith("-supply"):
                problems.append(
                    f"rail {n['file']}:{n['path']} com {prop} "
                    f"(proibido: nada energiza rail)")

    names63 = [n["name"] for n in nodes
               if n["file"] == "mt6899-mt6363.dtsi"
               and "regulator-compatible" in n["props"]]
    gap = {name for name in names63
           if not any(re.match(p, name) for p in UPSTREAM_PATTERNS)}
    if gap != MT6363_UPSTREAM_GAP:
        problems.append(
            f"gap upstream mt6363-regulator {sorted(gap)} != "
            f"pinado {sorted(MT6363_UPSTREAM_GAP)} "
            f"(corrigir nome/gap e consciente, nao silencioso)")

    # Pareamento/shape por rail: conjunto+gap nao pegam swap
    # entre rails divergentes (ex. VBUCK7 buck <0 1 2>/300 sem
    # allow-set-load contra VRF09/VRFIO18 LDO <0 2>/180 com).
    for n in nodes:
        if n["file"] != "mt6899-mt6363.dtsi" \
                or "regulator-compatible" not in n["props"]:
            continue
        compat = re.search(
            r'"([^"]+)"',
            n["props"]["regulator-compatible"]).group(1)
        want_compat = mt6363_compat_of(n["name"])
        if compat != want_compat:
            problems.append(
                f"mt6363 {n['name']}: regulator-compatible "
                f"{compat!r} != {want_compat!r} (swap de rail?)")
        want_name = f'"mt6363_{compat.lower()}"'
        if n["props"].get("regulator-name") != want_name:
            problems.append(
                f"mt6363 {n['name']}: regulator-name "
                f"{n['props'].get('regulator-name')!r} != "
                f"{want_name} (nome de outro rail?)")
        if compat == "isink_load":
            want_modes = want_ramp = None
        elif re.match(r"^(VBUCK[1-7]|VS[1-3])$", compat):
            want_modes, want_ramp = "<0 1 2>", \
                f"<{MT6363_RAMP.get(compat, 180)}>"
        else:
            want_modes, want_ramp = "<0 2>", \
                f"<{MT6363_RAMP.get(compat, 180)}>"
        if n["props"].get("regulator-allowed-modes") != want_modes:
            problems.append(
                f"mt6363 {n['name']} ({compat}): allowed-modes "
                f"{n['props'].get('regulator-allowed-modes')!r} "
                f"!= {want_modes!r}")
        if n["props"].get("regulator-enable-ramp-delay") \
                != want_ramp:
            problems.append(
                f"mt6363 {n['name']} ({compat}): ramp-delay "
                f"{n['props'].get('regulator-enable-ramp-delay')!r}"
                f" != {want_ramp!r}")
        if ("regulator-allow-set-load" in n["props"]) \
                != (compat in MT6363_ALLOW_LOAD):
            problems.append(
                f"mt6363 {n['name']} ({compat}): allow-set-load "
                f"{'presente' if 'regulator-allow-set-load' in n['props'] else 'ausente'}"
                f" != vendor")

    # Override &spmi/&mt6363: parse_dts ignora "&label {", logo
    # flip/delete via override nao aparecia no NODE_COUNT.
    for fname, text in sorted(texts.items()):
        code = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
        for m in re.finditer(r"&(spmi|mt6363)\s*\{", code):
            depth, i = 1, m.end()
            while i < len(code) and depth:
                depth += {"{": 1, "}": -1}.get(code[i], 0)
                i += 1
            body = code[m.end():i - 1] if depth == 0 else ""
            if not body or re.search(
                    r"/delete-(?:node|property)/", body):
                problems.append(
                    f"{fname}: &{m.group(1)} override com "
                    f"/delete-*/ ou corpo ilegivel (apagaria o "
                    f"status disabled pinado, HW=0)")
            for status in re.findall(
                    r'status\s*=\s*"([^"]+)"', body):
                if status != "disabled":
                    problems.append(
                        f"{fname}: &{m.group(1)} override com "
                        f"status={status!r} (disabled-only, "
                        f"flip via override proibido)")
    return nodes


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--bindings-dir", required=True)
    ap.add_argument("--dts-dir", required=True)
    args = ap.parse_args(argv)
    problems = []
    check_schemas(args.bindings_dir, problems)
    nodes = check_dts(args.dts_dir, problems)
    compats = {first_compatible(n) for n in nodes} - {None}
    print(f"providers: {len(SCHEMAS)} schemas disabled-only, "
          f"{sum(NODE_COUNT.values())} nos provider pinados, "
          f"rails mt6363={len(MT6363_RAILS)} "
          f"mt6368={len(MT6368_RAILS)}, "
          f"gap upstream mt6363={sorted(MT6363_UPSTREAM_GAP)}")
    print(f"compatibles (1a posicao, sem regulator-compatible): "
          f"{len(compats)} unicos no DTS alvo")
    if problems:
        for p in problems:
            print(f"FAIL {p}", file=sys.stderr)
        print(f"providers-binding: FAIL ({len(problems)} problemas)",
              file=sys.stderr)
        return 1
    print("providers-binding: OK (disabled-only + inventario; "
          "dt_binding_check/dtbs_check upstream = fase B)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
