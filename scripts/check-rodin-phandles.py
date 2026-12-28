#!/usr/bin/env python3
"""Lane 05-phandles (+L7): audit clocks/power-domains/iommus/resets/
phys/dmas/interrupt-parent/supplies.

Reachable-tree audit only: expand quoted #include from the entry .dts,
strip comments (so phandles mentioned in prose do not count), then check
every in-scope property reference:

  FAIL  dangling &label (not defined in the reachable tree)
  FAIL  NOT-A-PROVIDER: consumer wired to a node that does not declare
        the matching provider property (#clock-cells for clocks,
        #reset-cells for resets, #power-domain-cells, #iommu-cells,
        #phy-cells for phys, #dma-cells for dmas,
        interrupt-controller + #interrupt-cells for interrupt-parent,
        regulator-* for *-supply) -- sem provider, nao ligar
  FAIL  interrupts specifier arity != effective interrupt-parent
        #interrupt-cells (explicit or inherited interrupt-parent;
        interrupt-parent itself takes 0 arguments)
  FAIL  CELLS-ARITY: argument count after &label != provider #*-cells
        (a *-supply phandle takes 0 arguments)
  FAIL  &label override of a label never defined in the reachable tree
  FAIL  effectively-enabled consumer -> effectively-disabled provider
  FAIL  duplicate label definition, missing/cyclic include, malformed DTS
  INFO  disabled consumer -> disabled provider (intentional fail-closed
        wiring description; the consumer never probes, so no deferral)

Effective status = last status in expansion order (definition, then
&label overrides), default "okay" when absent, and a disabled ancestor
disables the subtree.  Exit 0 = pass, 1 = audit failure, 2 = bad input.
No file is modified; this is a read-only guard.
"""
import argparse
import re
import sys
from collections import Counter
from pathlib import Path

IN_SCOPE = re.compile(
    r"^(clocks|assigned-clocks|power-domains|iommus|resets|phys|dmas|"
    r"interrupt-parent|[A-Za-z0-9_,+-]+-supply|supply)$"
)
INCLUDE_RE = re.compile(r'^\s*#include\s*(?:"([^"]+)"|<([^>]+)>)')
LABEL_RE = r"[A-Za-z_][A-Za-z0-9_]*"
REF_RE = re.compile(r"&(" + LABEL_RE + r")\b")
PROVIDER_CELLS = {
    "clocks": "#clock-cells", "assigned-clocks": "#clock-cells",
    "power-domains": "#power-domain-cells", "iommus": "#iommu-cells",
    "resets": "#reset-cells", "phys": "#phy-cells",
    "dmas": "#dma-cells",
}
CELLS_PROPS = frozenset(PROVIDER_CELLS.values()) | {"#interrupt-cells"}
STATUS_RE = re.compile(r'^status\s*=\s*"([^"]*)"\s*$')
NODE_RE = re.compile(
    r"^(?:(" + LABEL_RE + r")\s*:\s*)?(&" + LABEL_RE + r"|/|[^\s{};]+)\s*$"
)


class BadInput(Exception):
    pass


def expand(entry: Path, stack=(), seen=None):
    """Yield (path, lineno, text) with quoted includes inlined in order."""
    if seen is None:
        seen = []
    entry = entry.resolve()
    if entry in stack:
        raise BadInput(f"include cycle: {entry.name}")
    if not entry.is_file():
        raise BadInput(f"missing file: {entry}")
    text = entry.read_text(encoding="utf-8", errors="strict")
    if not text.strip():
        raise BadInput(f"empty file: {entry}")
    seen.append(entry)
    cond_depth = 0
    for lineno, line in enumerate(text.splitlines(), 1):
        if re.match(r"\s*#(define|undef)\b", line):
            continue  # macros carry no nodes/phandles
        if re.match(r"\s*#(ifdef|ifndef|if)\b", line):
            cond_depth += 1
            continue
        if re.match(r"\s*#endif\b", line):
            cond_depth -= 1
            if cond_depth < 0:
                raise BadInput(f"{entry.name}:{lineno}: #endif without #if")
            continue
        if re.match(r"\s*#(else|elif)\b", line):
            raise BadInput(f"{entry.name}:{lineno}: unsupported #{line.strip()}")
        if cond_depth and line.strip() and not line.strip().startswith(("/*", "*", "//")):
            # Only macro guards are auditable without a preprocessor;
            # conditional nodes would make status order ambiguous.
            raise BadInput(
                f"{entry.name}:{lineno}: node/property inside #if block")
        m = INCLUDE_RE.match(line)
        if m and m.group(1):
            yield from expand(entry.parent / m.group(1),
                              stack + (entry,), seen)
        elif m:  # <dt-bindings/...>: macros only, no nodes to audit
            continue
        else:
            yield entry, lineno, line
    return seen


def strip_comments(lines):
    """Blank /* */ and // comments, preserving lines and strings."""
    out, in_block = [], False
    for path, lineno, line in lines:
        buf, i, in_str = [], 0, False
        while i < len(line):
            two = line[i:i + 2]
            if in_block:
                if two == "*/":
                    in_block, i = False, i + 2
                else:
                    i += 1
            elif in_str:
                buf.append(line[i])
                if line[i] == '"' and line[i - 1] != "\\":
                    in_str = False
                i += 1
            elif two == "/*":
                in_block, i = True, i + 2
            elif two == "//":
                break
            else:
                buf.append(line[i])
                in_str = line[i] == '"'
                i += 1
        out.append((path, lineno, "".join(buf)))
    if in_block:
        raise BadInput("unterminated /* comment")
    return out


class Frame:
    __slots__ = ("label", "name", "override", "path", "lineno",
                 "ancestors", "fid")

    def __init__(self, label, name, override, path, lineno, ancestors, fid):
        self.label, self.name, self.override = label, name, override
        self.path, self.lineno = path, lineno
        self.ancestors, self.fid = ancestors, fid


def parse(lines):
    """Return (labels, final_status, refs, errors).

    labels: label -> Frame of its (single) definition
    final_status: label -> last status string seen for it
    refs: dicts with prop/consumer frame/provider label/location
    """
    labels, final_status, refs, errors = {}, {}, [], []
    provider_props, overrides = {}, {}  # label -> {cells, regulator}
    irq_parent, irq_specs = {}, []  # fid -> label; (frame, groups, loc)
    stack, fid = [], 0
    # Flatten to a char stream tagged with (path, lineno) per line.
    stmt, stmt_loc = [], None

    def flush_stmt(delim, loc):
        nonlocal fid
        text = " ".join("".join(stmt).split())
        stmt.clear()
        if delim == "{":
            m = NODE_RE.match(text)
            if not m:
                raise BadInput(f"{loc[0].name}:{loc[1]}: bad node {text!r}")
            label, name = m.group(1), m.group(2)
            override = name.startswith("&")
            if override:
                if label:
                    raise BadInput(f"{loc[0].name}:{loc[1]}: labelled override")
                label = name[1:]
            if override:
                overrides.setdefault(label, loc)
            fid += 1
            frame = Frame(label, name, override, loc[0], loc[1],
                          tuple(stack), fid)
            if label and not override:
                if label in labels:
                    prev = labels[label]
                    errors.append(
                        f"duplicate label &{label}: {prev.path.name}:"
                        f"{prev.lineno} and {loc[0].name}:{loc[1]}")
                else:
                    labels[label] = frame
            stack.append(frame)
        elif delim == ";":
            if not text or text.startswith("/dts-v1/") or \
                    text.startswith("/plugin/"):
                return
            if not stack:
                return  # top-level directive, no consumer
            frame = stack[-1]
            sm = STATUS_RE.match(text)
            if sm:
                if sm.group(1) not in ("okay", "disabled", "fail",
                                       "reserved"):
                    errors.append(
                        f"{loc[0].name}:{loc[1]}: unknown status "
                        f"{sm.group(1)!r}")
                if frame.label:
                    final_status[frame.label] = sm.group(1)
                else:
                    final_status[f"#{frame.fid}"] = sm.group(1)
                return
            if text == "interrupt-controller" and frame.label:
                info = provider_props.setdefault(
                    frame.label, {"cells": {}, "regulator": False})
                info["irq_controller"] = True
                return
            pm = re.match(r"^([^\s=]+)\s*=(.*)$", text)
            if not pm:
                return
            prop, value = pm.group(1), pm.group(2).strip()
            if prop == "interrupt-parent":
                m = REF_RE.search(value)
                if m:
                    irq_parent[frame.fid] = m.group(1)
            elif prop == "interrupts":
                groups = [len(g.split()) for g in
                          re.findall(r"<([^<>]*)>", value)]
                if groups:
                    irq_specs.append((frame, groups, loc))
            if frame.label and (prop in CELLS_PROPS or
                                prop.startswith("regulator-") or
                                (prop == "compatible" and
                                 "regulator" in value)):
                info = provider_props.setdefault(
                    frame.label, {"cells": {}, "regulator": False})
                if prop in CELLS_PROPS:
                    cm = re.fullmatch(r"<\s*(\d+)\s*>", value)
                    if not cm:
                        errors.append(
                            f"{loc[0].name}:{loc[1]}: malformed {prop} "
                            f"{value!r}")
                    elif prop in info["cells"] and \
                            info["cells"][prop] != int(cm.group(1)):
                        errors.append(
                            f"conflicting {prop} for &{frame.label}: "
                            f"{info['cells'][prop]} vs {cm.group(1)}")
                    else:
                        info["cells"][prop] = int(cm.group(1))
                else:
                    info["regulator"] = True
            if IN_SCOPE.match(prop):
                groups = re.findall(r"<([^<>]*)>", value)
                if not groups:  # bare &label: arity unknowable, still audit
                    for provider in REF_RE.findall(value):
                        refs.append({"prop": prop, "consumer": frame,
                                     "provider": provider, "args": None,
                                     "path": loc[0], "lineno": loc[1]})
                for group in groups:
                    toks = [t.strip(",") for t in group.split()]
                    for i, tok in enumerate(toks):
                        rm = re.fullmatch(r"&(" + LABEL_RE + r")", tok)
                        if not rm:
                            continue
                        args = 0
                        for nxt in toks[i + 1:]:
                            if nxt.startswith("&"):
                                break
                            args += 1
                        refs.append({"prop": prop, "consumer": frame,
                                     "provider": rm.group(1), "args": args,
                                     "path": loc[0], "lineno": loc[1]})
        elif delim == "}":
            if text:
                raise BadInput(f"{loc[0].name}:{loc[1]}: junk {text!r}")
            if not stack:
                raise BadInput(f"{loc[0].name}:{loc[1]}: unbalanced }}")
            stack.pop()

    for path, lineno, line in lines:
        in_str = False
        for ch in line:
            if stmt_loc is None and not ch.isspace():
                stmt_loc = (path, lineno)
            if in_str:
                stmt.append(ch)
                in_str = ch != '"'
            elif ch == '"':
                in_str = True
                stmt.append(ch)
            elif ch in "{};":
                flush_stmt(ch, stmt_loc or (path, lineno))
                stmt_loc = None
            else:
                stmt.append(ch)
        stmt.append("\n")
    if stack:
        raise BadInput("unbalanced {: %d node(s) never closed" % len(stack))
    if "".join(stmt).strip():
        raise BadInput("trailing text without ; or }")
    for label, loc in sorted(overrides.items()):
        if label not in labels:
            errors.append(
                f"override of undefined label &{label} "
                f"({loc[0].name}:{loc[1]})")
    return (labels, final_status, refs, errors, provider_props,
            irq_parent, irq_specs)


def effective(frame, labels, final_status):
    """'disabled' if frame or any ancestor is disabled, else 'okay'."""
    chain = [frame] + list(reversed(frame.ancestors))
    for fr in chain:
        key = fr.label if fr.label else f"#{fr.fid}"
        if final_status.get(key, "okay") == "disabled":
            return "disabled"
    return "okay"


def audit(entry: Path):
    seen = []
    lines = strip_comments(list(expand(entry, seen=seen)))
    (labels, final_status, refs, errors, provider_props,
     irq_parent, irq_specs) = parse(lines)
    counts, kinds = Counter(), Counter()
    for ref in refs:
        counts[ref["prop"]] += 1
        consumer = ref["consumer"]
        cname = consumer.label or consumer.name
        loc = f"{ref['path'].name}:{ref['lineno']}"
        provider = labels.get(ref["provider"])
        if provider is None:
            errors.append(
                f"DANGLING {loc} {cname} {ref['prop']} -> "
                f"&{ref['provider']} (not defined in reachable tree)")
            kinds["dangling"] += 1
            continue
        info = provider_props.get(ref["provider"],
                                  {"cells": {}, "regulator": False})
        required = PROVIDER_CELLS.get(ref["prop"])
        if ref["prop"] == "interrupt-parent":
            cells = info["cells"].get("#interrupt-cells")
            if cells is None or not info.get("irq_controller"):
                errors.append(
                    f"NOT-A-PROVIDER {loc} {cname} interrupt-parent -> "
                    f"&{ref['provider']} lacks interrupt-controller/"
                    f"#interrupt-cells ({provider.path.name}:"
                    f"{provider.lineno}); sem provider, nao ligar")
                kinds["not-a-provider"] += 1
            elif ref["args"] not in (None, 0):
                errors.append(
                    f"CELLS-ARITY {loc} {cname} interrupt-parent -> "
                    f"&{ref['provider']} takes 0 args, "
                    f"got {ref['args']}")
                kinds["cells-arity"] += 1
        elif required is not None:
            cells = info["cells"].get(required)
            if cells is None:
                errors.append(
                    f"NOT-A-PROVIDER {loc} {cname} {ref['prop']} -> "
                    f"&{ref['provider']} lacks {required} "
                    f"({provider.path.name}:{provider.lineno}); "
                    f"sem provider, nao ligar")
                kinds["not-a-provider"] += 1
            elif ref["args"] is not None and ref["args"] != cells:
                errors.append(
                    f"CELLS-ARITY {loc} {cname} {ref['prop']} -> "
                    f"&{ref['provider']} takes {cells} arg(s), "
                    f"got {ref['args']}")
                kinds["cells-arity"] += 1
        elif not info["regulator"]:
            errors.append(
                f"NOT-A-PROVIDER {loc} {cname} {ref['prop']} -> "
                f"&{ref['provider']} has no regulator-* property "
                f"({provider.path.name}:{provider.lineno}); "
                f"sem provider, nao ligar")
            kinds["not-a-provider"] += 1
        elif ref["args"] not in (None, 0):
            errors.append(
                f"CELLS-ARITY {loc} {cname} {ref['prop']} -> "
                f"&{ref['provider']} supply takes 0 args, "
                f"got {ref['args']}")
            kinds["cells-arity"] += 1
        cstat = effective(consumer, labels, final_status)
        pstat = effective(provider, labels, final_status)
        ref["detail"] = (f"{loc} &{cname}({cstat}) {ref['prop']} -> "
                         f"&{ref['provider']}({pstat}) "
                         f"[{provider.path.name}:{provider.lineno}]")
        kinds[f"{cstat}->{pstat}"] += 1
        if cstat == "okay" and pstat == "disabled":
            errors.append(
                f"ENABLED->DISABLED {loc} {cname} {ref['prop']} -> "
                f"&{ref['provider']} ({provider.path.name}:"
                f"{provider.lineno})")
    # interrupts arity vs effective (explicit/inherited) parent.
    irq_checked = 0
    for frame, groups, loc in irq_specs:
        chain = [frame] + list(reversed(frame.ancestors))
        if frame.override and frame.label in labels:
            base = labels[frame.label]
            chain += [base] + list(reversed(base.ancestors))
        parent = next((irq_parent[f.fid] for f in chain
                       if f.fid in irq_parent), None)
        if parent is None or parent not in labels:
            continue  # dangling parent already FAILs as a ref
        cells = provider_props.get(parent, {}).get(
            "cells", {}).get("#interrupt-cells")
        if cells is None:
            continue  # NOT-A-PROVIDER already FAILs as a ref
        irq_checked += 1
        bad = [n for n in groups if n != cells]
        if bad:
            errors.append(
                f"IRQ-CELLS-ARITY {loc[0].name}:{loc[1]} "
                f"{frame.label or frame.name} interrupts specifier(s) "
                f"{bad} != &{parent} #interrupt-cells <{cells}>")
            kinds["irq-cells-arity"] += 1
    counts["interrupts-checked"] = irq_checked
    inventory = {}
    refcount = Counter(r["provider"] for r in refs)
    for kind, cells_prop in (("clock", "#clock-cells"),
                             ("reset", "#reset-cells"),
                             ("power-domain", "#power-domain-cells"),
                             ("iommu", "#iommu-cells"),
                             ("phy", "#phy-cells"),
                             ("dma", "#dma-cells"),
                             ("interrupt", "#interrupt-cells")):
        inventory[kind] = sorted(
            (label, effective(labels[label], labels, final_status),
             refcount.get(label, 0))
            for label, info in provider_props.items()
            if cells_prop in info["cells"] and label in labels)
    inventory["regulator"] = sorted(
        (label, effective(labels[label], labels, final_status),
         refcount.get(label, 0))
        for label, info in provider_props.items()
        if info["regulator"] and label in labels)
    return seen, labels, refs, counts, kinds, errors, inventory


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("entry", type=Path, help="entry .dts to expand")
    ap.add_argument("--verbose", action="store_true",
                    help="list every in-scope reference")
    args = ap.parse_args(argv)
    try:
        seen, labels, refs, counts, kinds, errors, inventory = \
            audit(args.entry)
    except (BadInput, OSError, UnicodeDecodeError) as exc:
        print(f"ERROR: {exc}")
        return 2
    reachable = sorted({p.name for p in seen})
    siblings = sorted(p.name for p in args.entry.resolve().parent.glob("*.dts*")
                      if p.suffix in (".dts", ".dtsi"))
    unreachable = [n for n in siblings if n not in reachable]
    print(f"entry={args.entry.name} reachable_files={len(reachable)} "
          f"labels={len(labels)} in_scope_refs={len(refs)}")
    for prop in ("clocks", "assigned-clocks", "power-domains", "iommus",
                 "resets", "phys", "dmas", "interrupt-parent"):
        print(f"  {prop} refs: {counts.get(prop, 0)}")
    print(f"  interrupts checked: {counts.get('interrupts-checked', 0)}")
    supplies = sum(v for k, v in counts.items() if k.endswith("supply"))
    print(f"  *-supply refs: {supplies}")
    for kind in sorted(kinds):
        print(f"  consumer->provider {kind}: {kinds[kind]}")
    print(f"  unreachable_siblings: {unreachable or 'none'}")
    for kind in ("clock", "reset", "power-domain", "iommu", "phy",
                 "dma", "interrupt", "regulator"):
        provs = inventory[kind]
        orphan = sum(1 for _, _, n in provs if n == 0)
        line = (f"  {kind} providers: {len(provs)} "
                f"(sem consumidor: {orphan})")
        if kind == "reset" and not provs:
            line += " -- SEM PROVIDER: resets nao pode ser ligado"
        print(line)
        if kind != "regulator" or args.verbose:
            for label, stat, n in provs:
                print(f"    &{label}({stat}) refs={n}")
    if args.verbose:
        for ref in refs:
            print("  ref: " + ref.get("detail", f"&{ref['provider']} DANGLING"))
    for err in errors:
        print(f"FAIL: {err}")
    print("RESULT: " + ("FAIL" if errors else "PASS"))
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
