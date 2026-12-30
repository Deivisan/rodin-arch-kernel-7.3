#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Gate clocks/resets por power-domain SCPSYS/HFRP MT6899 (rodin 7.3).

NAO-FLASHABLE, HW=0, ENABLE_ALLOWED=0: so le fonte, nada de hardware.
Hoje nenhum dominio declara clock/reset: vendor basic/subsys clocks
nao portados (mt6899-pm-domains.h), topckgen/camsys sem provider
provado e nao ha provider de resets no DTS. Este gate trava a
coerencia driver<->DTS por dominio ANTES de qualquer wiring entrar,
para um flip futuro nao herdar declaracao torta.

Ja coberto em outro lugar (nao duplicado aqui):
  - check-rodin-scpsys-hfrp-domains.py: clocks/clock-names/
    assigned-clocks* no mt6899-scpsys.dtsi, em override
    &scpsys/&hfrpsys e clocks/clock-names no binding; particao
    direct-ctl/HWV/hole, status disabled, consumidores.
  - check-rodin-resets-idx.py + check-rodin-arity-clock-irq-names.py:
    qualquer consumidor de resets no DTS (PROVIDER_MAX vazio),
    reset-names/clock-names orfao/duplicado, contagem names x
    entradas, celulas do provider.
  - check-rodin-provider-override-props.py: override de controlador
    so reafirma status disabled.

Adjacente NAO coberto, alvo deste gate:
  - lado driver: .clk_names/.num_clks em mt6899-pm-domains.h (campo
    upstream, ex. patches 0002/0008) nao era lido por checker nenhum:
    nome duplicado/vazio, num_clks != tamanho do array, array
    inexistente, mesmo clock reivindicado por 2 dominios, ou
    clk_names sem clock-names identico (ordem inclusa) no filho DTS
    do mesmo (controlador, ID) passava verde. Campo de resets no
    driver (.resets/.reset_names/.num_resets) idem: struct nao tem
    modelo provado, declarar = FAIL. Vale tambem dentro da
    definicao das macros MT6899_HFRP/HWV_DOMAIN e em entrada sem
    designador [MT6899_POWER_DOMAIN_*]: campo fora de entrada
    parseada reprova (scan residual, fail-closed).
  - binding: resets/reset-names/assigned-clocks* declarados no
    mediatek,mt6899-power-controller.yaml (hfrp so barra
    clocks/clock-names la).
  - coerencia por dominio: contagem clocks x clock-names e resets x
    reset-names no filho, especificador <&provider id> repetido no
    dominio ou reivindicado por 2 dominios, provider sem label/
    #clock-cells/#reset-cells no DTS mediatek, numero de celulas
    divergente do provider, clocks/resets fora de filho
    power-domain no scpsys.dtsi (controlador/syscon sem dono).
  - registry PROVEN vazio (fail-closed, mesmo padrao do
    PROVIDER_MAX de resets-idx): qualquer clock/reset declarado por
    dominio reprova ate o integrador registrar aqui, com prova de
    provider/driver, a lista exata (provider, id, nome) na ordem
    declarada. Abrir o registry nao afrouxa contagem/ordem/dup.

Uso: check-rodin-scpsys-clk-reset.py [--root DIR] | --self-test
Exit 0 = pass, 1 = gate violado, 2 = entrada ruim.
"""
import re
import sys
from pathlib import Path

HEADER = "drivers/pmdomain/mediatek/mt6899-pm-domains.h"
SCPSYS_DTSI = "arch/arm64/boot/dts/mediatek/mt6899-scpsys.dtsi"
DTS_DIR = "arch/arm64/boot/dts/mediatek"
BINDING = ("Documentation/devicetree/bindings/power/"
           "mediatek,mt6899-power-controller.yaml")
BINDINGS_H = "include/dt-bindings/power/mediatek,mt6899-power.h"

# (controlador, ID) -> {"clocks": [(label, (celulas...), nome), ...],
#                       "resets": [(label, (celulas...), nome), ...]}
# Vazio de proposito: sem provider provado, declaracao nao entra.
PROVEN = {}

ARRAYS = {  # array no header -> controlador
    "scpsys_domain_data_mt6899": "scpsys",
    "hfrpsys_domain_data_mt6899": "hfrpsys",
    "hfrpsys_hwv_domain_data_mt6899": "hfrpsys",
}
CLK_PROPS = ("clocks", "clock-names", "assigned-clocks",
             "assigned-clock-rates", "assigned-clock-parents")
RST_PROPS = ("resets", "reset-names")


def strip_comments(text):
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return re.sub(r"//[^\n]*", "", text)


def balanced(text, start):
    """Indice apos o '}' que fecha o '{' em start (sem strings)."""
    depth = 0
    for i in range(start, len(text)):
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                return i + 1
    return -1


def parse_ids(bindings_h):
    ids = {}
    for name, val in re.findall(
            r"#define\s+MT6899_POWER_DOMAIN_(\w+)\s+(\d+)", bindings_h):
        ids[name] = int(val)
    return ids


def parse_driver(header, ids):
    """{(ctrl, id): {name, clk_names|None, num_clks|None}}, erros."""
    code = strip_comments(header)
    errors, domains = [], {}
    parsed_spans = []  # trechos de entrada de dominio ja lidos
    arrays = {}
    for arr, body in re.findall(
            r"static\s+const\s+char\s*\*\s*const\s+(\w+)\s*\[\]\s*=\s*"
            r"\{([^{}]*)\}", code):
        arrays[arr] = re.findall(r'"([^"]*)"', body)
    for arr_name, ctrl in ARRAYS.items():
        m = re.search(r"\b" + arr_name + r"\[\]\s*=\s*\{", code)
        if not m:
            errors.append(f"driver: array {arr_name} ausente")
            continue
        end = balanced(code, m.end() - 1)
        if end < 0:
            errors.append(f"driver: array {arr_name} sem fechar")
            continue
        body = code[m.end():end - 1]
        for em in re.finditer(r"\[MT6899_POWER_DOMAIN_(\w+)\]\s*=\s*",
                              body):
            macro, rest = em.group(1), body[em.end():]
            entry = {"name": None, "clk_names": None, "num_clks": None}
            macro_m = re.match(
                r'MT6899_(?:HFRP|HWV)_DOMAIN\(\s*"([^"]+)"', rest)
            if macro_m:
                entry["name"] = macro_m.group(1)
                chunk = rest[:rest.find("),") + 2]
            elif rest.startswith("{"):
                cend = balanced(rest, 0)
                chunk = rest[:cend] if cend > 0 else rest
                nm = re.search(r'\.name\s*=\s*"([^"]+)"', chunk)
                entry["name"] = nm.group(1) if nm else None
            else:
                errors.append(f"driver {ctrl}/{macro}: entrada ilegivel")
                continue
            rest_start = m.end() + em.end()
            parsed_spans.append((rest_start, rest_start + len(chunk)))
            where = f"driver {ctrl}/{entry['name'] or macro}"
            for field in ("resets", "reset_names", "num_resets",
                          "reset_name"):
                if re.search(r"\." + field + r"\b", chunk):
                    errors.append(f"{where}: .{field} sem modelo provado")
            cm = re.search(r"\.clk_names\s*=\s*(\w+)", chunk)
            if cm:
                if cm.group(1) in arrays:
                    entry["clk_names"] = arrays[cm.group(1)]
                else:
                    errors.append(f"{where}: clk_names array "
                                  f"{cm.group(1)} nao definido no header")
                    entry["clk_names"] = []
            elif ".clk_names" in chunk:
                errors.append(f"{where}: .clk_names ilegivel")
                entry["clk_names"] = []
            num = re.search(r"\.num_clks\s*=\s*(?:ARRAY_SIZE\(\s*(\w+)"
                            r"\s*\)|(\d+))", chunk)
            if num:
                if num.group(2) is not None:
                    entry["num_clks"] = int(num.group(2))
                elif num.group(1) in arrays:
                    entry["num_clks"] = len(arrays[num.group(1)])
                else:
                    errors.append(f"{where}: ARRAY_SIZE({num.group(1)}) "
                                  "de array nao definido")
            elif ".num_clks" in chunk:
                errors.append(f"{where}: .num_clks ilegivel")
            if macro not in ids:
                errors.append(f"{where}: macro sem ID no dt-bindings")
                continue
            key = (ctrl, ids[macro])
            if key in domains:
                errors.append(f"{where}: dominio duplicado na tabela")
            domains[key] = entry
    # Campo de clock/reset fora de entrada parseada (definicao de
    # macro MT6899_HFRP/HWV_DOMAIN, entrada posicional/sem
    # designador, tabela nova) escapava da leitura por dominio:
    # reprova sem modelar a forma nova (fail-closed).
    residual = list(code)
    for start, end in parsed_spans:
        residual[start:end] = " " * (end - start)
    residual = "".join(residual)
    for field in ("clk_names", "num_clks", "resets", "reset_names",
                  "num_resets", "reset_name"):
        if re.search(r"\." + field + r"\b", residual):
            errors.append(f"driver: .{field} fora de entrada de "
                          "dominio parseada (macro/tabela nao "
                          "modelada, fail-closed)")
    return domains, errors


class Node:
    def __init__(self, header):
        self.header = header
        self.props = []      # [(nome, valor)]
        self.children = []

    @property
    def label(self):
        m = re.match(r"(\w+)\s*:", self.header)
        return m.group(1) if m else None

    @property
    def name(self):
        h = re.sub(r"^\w+\s*:\s*", "", self.header)
        return h.split()[0] if h.split() else ""

    def prop(self, name):
        vals = [v for k, v in self.props if k == name]
        return vals


def parse_dts(text):
    root, stack, buf = Node(""), [], ""
    for tok in re.split(r"([{};])", strip_comments(text)):
        if tok == "{":
            node = Node(buf.strip().split("\n")[-1].strip())
            (stack[-1].children if stack else root.children).append(node)
            stack.append(node)
            buf = ""
        elif tok == "}":
            if stack:
                stack.pop()
            buf = ""
        elif tok == ";":
            s = buf.strip()
            if stack and "=" in s:
                k, v = s.split("=", 1)
                stack[-1].props.append((k.strip(), v.strip()))
            elif stack and s:
                stack[-1].props.append((s, ""))
            buf = ""
        else:
            buf += tok
    return root


def walk(node, path=()):
    yield node, path
    for child in node.children:
        yield from walk(child, path + (node,))


def specifiers(value):
    """'<&a 1>, <&b 2 3>' -> [(label, (celulas str,...))]."""
    out = []
    for grp in re.findall(r"<([^<>]*)>", value):
        toks = grp.split()
        if toks and toks[0].startswith("&"):
            out.append((toks[0][1:], tuple(toks[1:])))
        elif toks:
            out.append((None, tuple(toks)))
    return out


def names_of(value):
    return re.findall(r'"([^"]*)"', value)


def check_texts(header, dtsi, binding, bindings_h, label_cells):
    errors = []
    ids = parse_ids(bindings_h)
    if not ids:
        return ["dt-bindings: nenhum MT6899_POWER_DOMAIN_* lido"]
    driver, derr = parse_driver(header, ids)
    errors += derr

    # --- DTS: filhos power-domain por controlador + props sem dono
    dts = {}  # (ctrl, id) -> {clocks, clock-names, resets, reset-names}
    root = parse_dts(dtsi)
    for node, path in walk(root):
        ctrl = next((p.label for p in path
                     if p.label in ("scpsys", "hfrpsys")), None)
        is_domain = node.name.startswith("power-domain@")
        declared = [k for k, _ in node.props
                    if k in CLK_PROPS + RST_PROPS]
        if declared and not (is_domain and ctrl):
            errors.append(f"dts {node.header or '?'}: {declared} fora "
                          "de filho power-domain (sem dono)")
            continue
        if not (is_domain and ctrl):
            continue
        reg = node.prop("reg")
        dom_id = None
        if len(reg) == 1:
            tok = re.findall(r"[\w]+", reg[0])
            if len(tok) == 1 and tok[0].isdigit():
                dom_id = int(tok[0], 0)
            elif len(tok) == 1 and tok[0].startswith(
                    "MT6899_POWER_DOMAIN_"):
                dom_id = ids.get(tok[0][len("MT6899_POWER_DOMAIN_"):])
        if dom_id is None:
            if declared:
                errors.append(f"dts {ctrl}/{node.name}: reg ilegivel "
                              "com clocks/resets declarados")
            continue
        key = (ctrl, dom_id)
        if key in dts:
            errors.append(f"dts {ctrl}/{dom_id}: filho duplicado")
        entry = {}
        for prop in CLK_PROPS + RST_PROPS:
            vals = node.prop(prop)
            if len(vals) > 1:
                errors.append(f"dts {ctrl}/{dom_id}: {prop} duplicado")
            entry[prop] = vals[0] if vals else None
        dts[key] = entry

    # --- binding: resets/assigned nao podem abrir a porta
    for line in binding.splitlines():
        m = re.match(r'\s*"?(resets|reset-names|assigned-clocks[\w-]*)'
                     r'"?\s*:', line)
        if m:
            errors.append(f"binding: declara {m.group(1)} sem provider "
                          "provado (fail-closed)")

    # --- coerencia por dominio
    clk_name_owner, spec_owner = {}, {}
    for key in sorted(set(driver) | set(dts)):
        ctrl, dom_id = key
        drv = driver.get(key, {})
        node = dts.get(key)
        label = drv.get("name") or dom_id
        where = f"{ctrl}/{label}({dom_id})"
        drv_clks = drv.get("clk_names")
        if drv_clks is not None or drv.get("num_clks") is not None:
            if drv_clks is None or drv.get("num_clks") is None:
                errors.append(f"{where}: clk_names/num_clks um sem outro")
            elif drv["num_clks"] != len(drv_clks):
                errors.append(f"{where}: num_clks={drv['num_clks']} != "
                              f"{len(drv_clks)} nomes no array")
            for nm in drv_clks or []:
                if not nm:
                    errors.append(f"{where}: clk_names com nome vazio")
                elif nm in clk_name_owner:
                    errors.append(f"{where}: clock '{nm}' ja reivindicado"
                                  f" por {clk_name_owner[nm]}")
                else:
                    clk_name_owner[nm] = where
            if len(set(drv_clks or [])) != len(drv_clks or []):
                errors.append(f"{where}: clk_names duplicado no dominio")
        for kind, spec_prop, name_prop, cells_prop in (
                ("clocks", "clocks", "clock-names", "#clock-cells"),
                ("resets", "resets", "reset-names", "#reset-cells")):
            specs = specifiers(node[spec_prop]) \
                if node and node.get(spec_prop) else []
            dnames = names_of(node[name_prop]) \
                if node and node.get(name_prop) else []
            if node and (node.get(spec_prop) or node.get(name_prop)):
                if len(specs) != len(dnames):
                    errors.append(f"{where}: {spec_prop}={len(specs)} "
                                  f"entradas x {name_prop}={len(dnames)}")
                if len(set(dnames)) != len(dnames) or "" in dnames:
                    errors.append(f"{where}: {name_prop} duplicado/vazio")
            for spec in specs:
                prov, cells = spec
                if prov is None:
                    errors.append(f"{where}: {spec_prop} sem phandle "
                                  f"<{' '.join(cells)}>")
                    continue
                if prov not in label_cells:
                    errors.append(f"{where}: provider &{prov} sem label/"
                                  f"{cells_prop} no DTS mediatek")
                elif label_cells[prov].get(cells_prop) is not None and \
                        len(cells) != label_cells[prov][cells_prop]:
                    errors.append(f"{where}: <&{prov} ...> com "
                                  f"{len(cells)} celulas, provider "
                                  f"{cells_prop}="
                                  f"{label_cells[prov][cells_prop]}")
                claim = (kind, spec)
                if claim in spec_owner:
                    errors.append(f"{where}: {kind} <&{prov} "
                                  f"{' '.join(cells)}> ja reivindicado "
                                  f"por {spec_owner[claim]}")
                else:
                    spec_owner[claim] = where
            declared = [(p, c, n) for (p, c), n in zip(specs, dnames)]
            if declared and PROVEN.get(key, {}).get(kind) != declared:
                errors.append(f"{where}: {kind} {declared} fora do "
                              "registry PROVEN (sem prova, fail-closed)")
            if kind == "clocks":
                if (drv_clks or []) != dnames:
                    errors.append(f"{where}: clk_names driver "
                                  f"{drv_clks or []} != clock-names DTS "
                                  f"{dnames} (contagem/ordem)")
                if specs and key not in driver:
                    errors.append(f"{where}: clocks no DTS sem dominio "
                                  "na tabela driver")
    return errors


def collect_label_cells(root):
    cells = {}
    dts_dir = root / DTS_DIR
    if not dts_dir.is_dir():
        return cells
    for path in sorted(dts_dir.glob("*.dts*")):
        try:
            text = path.read_text(errors="strict")
        except (OSError, UnicodeDecodeError):
            continue
        for node, _ in walk(parse_dts(text)):
            if not node.label:
                continue
            entry = cells.setdefault(node.label, {})
            for prop in ("#clock-cells", "#reset-cells"):
                vals = node.prop(prop)
                if vals:
                    m = re.search(r"<\s*(\d+)\s*>", vals[0])
                    if m:
                        entry[prop] = int(m.group(1))
    return cells


def run(root):
    texts = {}
    for rel in (HEADER, SCPSYS_DTSI, BINDING, BINDINGS_H):
        path = root / rel
        if not path.is_file():
            print(f"FAIL entrada ausente: {rel}", file=sys.stderr)
            return 2
        texts[rel] = path.read_text(errors="strict")
    errors = check_texts(texts[HEADER], texts[SCPSYS_DTSI],
                         texts[BINDING], texts[BINDINGS_H],
                         collect_label_cells(root))
    for err in errors:
        print(f"FAIL {err}", file=sys.stderr)
    if errors:
        return 1
    print("PASS scpsys clk/reset por dominio: 0 clocks/resets "
          "declarados, driver<->DTS coerente, registry PROVEN vazio")
    return 0


SELF_HEADER = """
static const struct scpsys_domain_data scpsys_domain_data_mt6899[] = {
\t[MT6899_POWER_DOMAIN_MD] = { .name = "md", },
};
static const struct scpsys_domain_data hfrpsys_domain_data_mt6899[] = {
\t[MT6899_POWER_DOMAIN_ISP_MAIN] =
\t\tMT6899_HFRP_DOMAIN("isp-main", 0xE48),
};
static const struct scpsys_hwv_domain_data
hfrpsys_hwv_domain_data_mt6899[] = {
\t[MT6899_POWER_DOMAIN_ISP_VCORE] =
\t\tMT6899_HWV_DOMAIN("isp-vcore", 0),
};
"""
SELF_DTSI = """
scpsys: power-controller@1c001000 {
\tpower-domain@0 { reg = <0>; status = "disabled"; };
};
hfrpsys: power-controller@1163e000 {
\tpower-domain@2 { reg = <2>; status = "disabled"; };
};
"""
SELF_BINDING = "properties:\n  compatible:\n"
SELF_IDS = ("#define MT6899_POWER_DOMAIN_MD 0\n"
            "#define MT6899_POWER_DOMAIN_ISP_VCORE 1\n"
            "#define MT6899_POWER_DOMAIN_ISP_MAIN 2\n")


def self_test():
    base = (SELF_HEADER, SELF_DTSI, SELF_BINDING, SELF_IDS, {})
    cases = [("base sem clocks/resets", base, False)]
    clk_arr = ('static const char * const md_clks[] = { "a", "b" };\n'
               + SELF_HEADER.replace(
                   '.name = "md",',
                   '.name = "md", .clk_names = md_clks, '
                   '.num_clks = ARRAY_SIZE(md_clks),'))
    cases.append(("clk_names driver sem DTS",
                  (clk_arr, SELF_DTSI, SELF_BINDING, SELF_IDS, {}), True))
    cases.append(("num_clks divergente",
                  (clk_arr.replace("ARRAY_SIZE(md_clks)", "1"),
                   SELF_DTSI, SELF_BINDING, SELF_IDS, {}), True))
    cases.append(("clk_names duplicado",
                  (clk_arr.replace('"a", "b"', '"a", "a"'),
                   SELF_DTSI, SELF_BINDING, SELF_IDS, {}), True))
    dts_clk = SELF_DTSI.replace(
        'reg = <0>;', 'reg = <0>; clocks = <&topckgen 1>; '
        'clock-names = "a";')
    cases.append(("clocks DTS provider/registry sem prova",
                  (SELF_HEADER, dts_clk, SELF_BINDING, SELF_IDS, {}),
                  True))
    cases.append(("ordem driver x DTS trocada",
                  (clk_arr, SELF_DTSI.replace(
                      'reg = <0>;',
                      'reg = <0>; clocks = <&topckgen 1>, '
                      '<&topckgen 2>; clock-names = "b", "a";'),
                   SELF_BINDING, SELF_IDS,
                   {"topckgen": {"#clock-cells": 1}}), True))
    cases.append(("resets no binding",
                  (SELF_HEADER, SELF_DTSI,
                   "properties:\n  resets:\n", SELF_IDS, {}), True))
    cases.append(("resets no filho sem registry",
                  (SELF_HEADER, SELF_DTSI.replace(
                      'reg = <2>;',
                      'reg = <2>; resets = <&rst 3>; '
                      'reset-names = "isp";'),
                   SELF_BINDING, SELF_IDS,
                   {"rst": {"#reset-cells": 1}}), True))
    cases.append(("campo resets no driver",
                  (SELF_HEADER.replace('.name = "md",',
                                       '.name = "md", .num_resets = 1,'),
                   SELF_DTSI, SELF_BINDING, SELF_IDS, {}), True))
    macro_clk = ('static const char * const hfrp_clks[] = { "a" };\n'
                 '#define MT6899_HFRP_DOMAIN(_n, _c) { .name = _n, '
                 '.clk_names = hfrp_clks, '
                 '.num_clks = ARRAY_SIZE(hfrp_clks), }\n'
                 + SELF_HEADER)
    cases.append(("clk_names na definicao da macro HFRP",
                  (macro_clk, SELF_DTSI, SELF_BINDING, SELF_IDS, {}),
                  True))
    positional = ('static const char * const md_clks[] = { "a" };\n'
                  + SELF_HEADER.replace(
                      '[MT6899_POWER_DOMAIN_MD] = { .name = "md", }',
                      '{ .name = "md", .clk_names = md_clks, '
                      '.num_clks = ARRAY_SIZE(md_clks), }'))
    cases.append(("clk_names em entrada sem designador",
                  (positional, SELF_DTSI, SELF_BINDING, SELF_IDS, {}),
                  True))
    bad = 0
    for name, args, want_fail in cases:
        got_fail = bool(check_texts(*args))
        ok = got_fail == want_fail
        bad += not ok
        print(f"{'PASS' if ok else 'FAIL'} self-test {name}: "
              f"{'reprovou' if got_fail else 'passou'}")
    return 1 if bad else 0


def main(argv):
    root = Path(__file__).resolve().parent.parent
    args = list(argv[1:])
    if "--self-test" in args:
        return self_test()
    if "--root" in args:
        root = Path(args[args.index("--root") + 1])
    elif args:
        root = Path(args[0])
    return run(root)


if __name__ == "__main__":
    sys.exit(main(sys.argv))
