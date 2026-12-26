#!/usr/bin/env python3
"""Lane 05-phandles: audit clocks/power-domains/iommus/resets/supplies.

Reachable-tree audit only: expand quoted #include from the entry .dts,
strip comments (so phandles mentioned in prose do not count), then check
every in-scope property reference:

  FAIL  dangling &label (not defined in the reachable tree)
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
    r"^(clocks|assigned-clocks|power-domains|iommus|resets|"
    r"[A-Za-z0-9_,+-]+-supply|supply)$"
)
INCLUDE_RE = re.compile(r'^\s*#include\s*(?:"([^"]+)"|<([^>]+)>)')
LABEL_RE = r"[A-Za-z_][A-Za-z0-9_]*"
REF_RE = re.compile(r"&(" + LABEL_RE + r")\b")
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
            pm = re.match(r"^([^\s=]+)\s*=(.*)$", text)
            if pm and IN_SCOPE.match(pm.group(1)):
                for provider in REF_RE.findall(pm.group(2)):
                    refs.append({
                        "prop": pm.group(1), "consumer": frame,
                        "provider": provider,
                        "path": loc[0], "lineno": loc[1],
                    })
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
    return labels, final_status, refs, errors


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
    labels, final_status, refs, errors = parse(lines)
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
    return seen, labels, refs, counts, kinds, errors


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("entry", type=Path, help="entry .dts to expand")
    ap.add_argument("--verbose", action="store_true",
                    help="list every in-scope reference")
    args = ap.parse_args(argv)
    try:
        seen, labels, refs, counts, kinds, errors = audit(args.entry)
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
                 "resets"):
        print(f"  {prop} refs: {counts.get(prop, 0)}")
    supplies = sum(v for k, v in counts.items() if k.endswith("supply"))
    print(f"  *-supply refs: {supplies}")
    for kind in sorted(kinds):
        print(f"  consumer->provider {kind}: {kinds[kind]}")
    print(f"  unreachable_siblings: {unreachable or 'none'}")
    if args.verbose:
        for ref in refs:
            print("  ref: " + ref.get("detail", f"&{ref['provider']} DANGLING"))
    for err in errors:
        print(f"FAIL: {err}")
    print("RESULT: " + ("FAIL" if errors else "PASS"))
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
