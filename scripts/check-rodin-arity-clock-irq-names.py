#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Aridade clocks/clock-names, interrupts/interrupt-names e
phys/phy-names (rodin 7.3).

Fail-closed, host-only, sem pyyaml: cruza cada no DTS/DTSI de
arch/arm64/boot/dts/mediatek/ com o binding YAML do repo cujo
compatible casa, e reprova:

- nome duplicado em clock-names/interrupt-names;
- *-names sem a propriedade base, ou com contagem != base
  (base = grupos <...> de clocks/interrupts);
- *-names presente mas nao definido no binding;
- base presente e *-names exigido (required) mas ausente;
- base ausente mas exigido, ou fora de minItems/maxItems;
- *-names diferente dos const items do binding (ordem inclusa);
- furo de binding: *-names com const items e base com
  minItems == maxItems == len(names), mas *-names fora de
  required e de qualquer allOf/then/required condicional
  (ex.: dsi sem clocks validava; gpu e isento: interrupt-names
  e exigido no ramo status=okay e proibido no disabled);
- phys sem phy-names (e vice-versa): FAIL. Todo consumidor rodin
  nomeia o phy (ufshci "ufsphy", pcie "pcie-phy", dsi "dphy") e o
  xsphy tem duas portas #phy-cells=<1> (u2port0/u3port0): phys
  anonimo nao diz qual porta alimenta o controlador;
- forma nao suportada (interrupts-extended, clocks/phys sem
  phandle, grupo vazio, binding ilegivel): FAIL, nunca skip.

No sem binding no repo (compatible upstream) so passa nas regras
genericas (duplicado/orfao/contagem) e e contado no relatorio.
NAO-FLASHABLE, HW=0: leitura de fonte, nada de hardware.
"""
import re
import sys
from pathlib import Path

PAIRS = (("clocks", "clock-names"), ("interrupts", "interrupt-names"),
         ("phys", "phy-names"))


def strip_comments(text):
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return re.sub(r"//[^\n]*", "", text)


def parse_dts(text):
    """[(nome_no, {prop: valor_bruto})] so props diretas do no."""
    nodes, stack, buf = [], [], ""
    for tok in re.split(r"([{};])", strip_comments(text)):
        if tok == "{":
            stack.append([buf.strip().split("\n")[-1].strip(), {}])
            buf = ""
        elif tok == "}":
            if stack:
                nodes.append(stack.pop())
            buf = ""
        elif tok == ";":
            s = buf.strip()
            if stack and "=" in s:
                k, v = s.split("=", 1)
                stack[-1][1][k.strip()] = v.strip()
            buf = ""
        else:
            buf += tok
    if stack:
        raise ValueError("chaves nao fechadas no DTS")
    return nodes


def strings(value):
    return re.findall(r'"([^"]*)"', value)


def groups(value):
    return re.findall(r"<([^<>]*)>", value)


def _section(lines, key, indent):
    """Bloco de linhas sob 'key:' no nivel indent (sem a linha da chave)."""
    out, on = [], False
    pat = re.compile(r"^ {%d}%s:\s*$" % (indent, re.escape(key)))
    for ln in lines:
        if pat.match(ln):
            on = True
            continue
        if on:
            if ln.strip() and len(ln) - len(ln.lstrip()) <= indent:
                break
            out.append(ln)
    return out


def _consts(block):
    return re.findall(r"const:\s*\"?([^\s\"]+)\"?\s*$", "\n".join(block),
                      flags=re.M)


def _enum(block):
    vals = []
    for ln in block:
        m = re.search(r"enum:\s*\[(.*)\]", ln)
        if m:
            vals += [v.strip().strip("\"'") for v in m.group(1).split(",")]
        m = re.match(r"\s*-\s+([\w,.-]+)\s*$", ln)
        if m and "enum:" in "\n".join(block):
            vals.append(m.group(1))
    return vals


def _minmax(block):
    lo = hi = None
    for ln in block:
        m = re.match(r"\s*minItems:\s*(\d+)", ln)
        if m:
            lo = int(m.group(1))
        m = re.match(r"\s*maxItems:\s*(\d+)", ln)
        if m:
            hi = int(m.group(1))
    return lo, hi


def parse_binding(text, path="<binding>"):
    lines = text.splitlines()
    props = _section(lines, "properties", 0)
    if not props:
        raise ValueError(f"{path}: sem properties")
    compat_block = _section(props, "compatible", 2)
    compats = _consts(compat_block) + _enum(compat_block)
    compats = [c for c in dict.fromkeys(compats) if "," in c]
    required = []
    for ln in _section(lines, "required", 0):
        m = re.match(r"\s*-\s+\"?([\w#-]+)\"?\s*$", ln)
        if m:
            required.append(m.group(1))
    # required condicional (allOf/if/then): qualquer 'required:' indentado
    cond_required = set()
    for i, ln in enumerate(lines):
        if re.match(r"\s+required:\s*$", ln):
            for ln2 in lines[i + 1:]:
                m = re.match(r"\s*-\s+\"?([\w#-]+)\"?\s*$", ln2)
                if m:
                    cond_required.add(m.group(1))
                elif ln2.strip():
                    break
        m = re.search(r"required:\s*\[([^\]]*)\]", ln)
        if m:  # forma 'not: anyOf: required: [x]' tambem conta como tratada
            cond_required.update(v.strip().strip("\"'")
                                 for v in m.group(1).split(",") if v.strip())
    info = {"path": path, "compats": compats, "required": required,
            "cond_required": cond_required, "props": {}}
    for base, names in PAIRS:
        for key in (base, names):
            block = _section(props, key, 2)
            if block or any(re.match(r"^  %s:" % re.escape(key), ln)
                            for ln in props):
                lo, hi = _minmax(block)
                info["props"][key] = {"min": lo, "max": hi,
                                      "consts": _consts(block)}
    return info


def check_binding(info):
    errs = []
    for base, names in PAIRS:
        np_ = info["props"].get(names)
        bp = info["props"].get(base)
        if np_ and len(np_["consts"]) != len(set(np_["consts"])):
            errs.append(f"{info['path']}: {names} const duplicado")
        if (np_ and bp and np_["consts"] and bp["min"] is not None
                and bp["min"] == bp["max"] == len(np_["consts"])
                and names not in info["required"]
                and names not in info["cond_required"]):
            errs.append(
                f"{info['path']}: furo de binding: {names} tem "
                f"{len(np_['consts'])} consts e {base} e exatamente "
                f"{bp['min']}, mas {names} nao e required nem "
                f"condicional (no sem {base}/{names} valida)")
    return errs


def check_node(where, name, props, binding):
    errs = []
    if "interrupts-extended" in props:
        errs.append(f"{where} {name}: interrupts-extended nao suportado")
    for base, names in PAIRS:
        has_b, has_n = base in props, names in props
        nlist = strings(props[names]) if has_n else []
        blist = groups(props[base]) if has_b else []
        if has_b and not blist:
            errs.append(f"{where} {name}: {base} sem grupo <...>")
        if any(not g.strip() for g in blist):
            errs.append(f"{where} {name}: {base} com grupo vazio")
        if base in ("clocks", "phys") and any("&" not in g for g in blist):
            errs.append(f"{where} {name}: {base} sem phandle &")
        if len(nlist) != len(set(nlist)):
            errs.append(f"{where} {name}: {names} duplicado {nlist}")
        if has_n and not has_b:
            errs.append(f"{where} {name}: {names} sem {base}")
        if base == "phys" and has_b and not has_n:
            errs.append(f"{where} {name}: phys sem phy-names "
                        f"(consumidor rodin nomeia o phy)")
        if has_n and has_b and len(nlist) != len(blist):
            errs.append(f"{where} {name}: {names}={len(nlist)} != "
                        f"{base}={len(blist)}")
        if binding is None:
            continue
        bp = binding["props"].get(base)
        np_ = binding["props"].get(names)
        if has_n and np_ is None:
            errs.append(f"{where} {name}: {names} nao definido em "
                        f"{binding['path']}")
        if has_b and not has_n and names in binding["required"]:
            errs.append(f"{where} {name}: {base} sem {names} exigido "
                        f"por {binding['path']}")
        if not has_b and base in binding["required"]:
            errs.append(f"{where} {name}: {base} exigido por "
                        f"{binding['path']} mas ausente")
        if has_b and bp:
            if bp["min"] is not None and len(blist) < bp["min"]:
                errs.append(f"{where} {name}: {base}={len(blist)} < "
                            f"minItems {bp['min']}")
            if bp["max"] is not None and len(blist) > bp["max"]:
                errs.append(f"{where} {name}: {base}={len(blist)} > "
                            f"maxItems {bp['max']}")
        if has_n and np_ and np_["consts"] and nlist != np_["consts"]:
            errs.append(f"{where} {name}: {names} {nlist} != consts "
                        f"do binding {np_['consts']}")
    return errs


def check_texts(dts_texts, binding_texts):
    """dts_texts/binding_texts: {path: texto}. Retorna (erros, stats)."""
    errs, bindings, by_compat = [], [], {}
    for path, text in sorted(binding_texts.items()):
        try:
            info = parse_binding(text, path)
        except ValueError as e:
            errs.append(str(e))
            continue
        bindings.append(info)
        errs += check_binding(info)
        for c in info["compats"]:
            by_compat.setdefault(c, info)
    stats = {"bindings": len(bindings), "nodes": 0, "mapped": 0,
             "unmapped": []}
    for path, text in sorted(dts_texts.items()):
        try:
            nodes = parse_dts(text)
        except ValueError as e:
            errs.append(f"{path}: {e}")
            continue
        for name, props in nodes:
            if not any(k in props for pair in PAIRS for k in pair):
                continue
            stats["nodes"] += 1
            compats = strings(props.get("compatible", ""))
            binding = next((by_compat[c] for c in compats
                            if c in by_compat), None)
            if binding:
                stats["mapped"] += 1
            else:
                stats["unmapped"].append(f"{path} {name} {compats}")
            errs += check_node(path, name, props, binding)
    return errs, stats


def main(argv):
    root = Path(argv[1]) if len(argv) > 1 else Path(__file__).resolve().parent.parent
    dts_dir = root / "arch/arm64/boot/dts/mediatek"
    bind_dir = root / "Documentation/devicetree/bindings"
    if not dts_dir.is_dir() or not bind_dir.is_dir():
        print(f"FAIL: arvore incompleta em {root}", file=sys.stderr)
        return 1
    dts = {str(p.relative_to(root)): p.read_text()
           for p in sorted(dts_dir.iterdir())
           if p.suffix in (".dts", ".dtsi")}
    binds = {str(p.relative_to(root)): p.read_text()
             for p in sorted(bind_dir.rglob("*.yaml"))}
    if not dts or not binds:
        print("FAIL: sem DTS ou sem bindings", file=sys.stderr)
        return 1
    errs, stats = check_texts(dts, binds)
    for u in stats["unmapped"]:
        print(f"sem-binding-no-repo: {u}")
    if errs:
        for e in errs:
            print(f"FAIL: {e}", file=sys.stderr)
        return 1
    print(f"OK aridade clocks/interrupts/phys: {stats['nodes']} nos "
          f"({stats['mapped']} com binding, "
          f"{len(stats['unmapped'])} sem binding no repo), "
          f"{stats['bindings']} bindings")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
