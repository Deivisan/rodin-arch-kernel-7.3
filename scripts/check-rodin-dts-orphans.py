#!/usr/bin/env python3
# Fail closed: every *.dtsi next to mt6899-rodin.dts must be reachable
# from it through quoted #include lines, no file may be included more
# than once in the expansion, and no label may be defined twice in the
# reachable set (dtc rejects duplicate labels; an orphan fragment that
# redefines a live label is a merge accident waiting to happen -- that
# is exactly how mt6899-apu-iommu-power.dtsi lingered after 54fbb23
# dropped its include in favour of the mt6899-iommu-smi.dtsi copy).
# NAO-FLASHABLE, HW=0: this proves include-graph hygiene only.
#
# Usage: check-rodin-dts-orphans.py [dts-dir] [root.dts]
#   dts-dir defaults to arch/arm64/boot/dts/mediatek relative to this
#   script; root defaults to mt6899-rodin.dts inside dts-dir.
# Angle-bracket includes (<dt-bindings/...>) are not fragments of this
# directory and are ignored.  Comments are stripped (string-aware, so
# a "/*" or "//" inside a string literal hides nothing) before
# parsing so a commented-out include or label never counts, and so
# are literal `#if 0` regions: cpp drops them before dtc, so an
# include parked
# there never makes its fragment reachable (it stays an orphan).
import pathlib
import re
import sys
from collections import Counter, defaultdict

# No space is required after the directive: #include"frag.dtsi"
# is valid cpp and duplicates the fragment (duplicate labels in
# dtc) while a [ \t]+ here counted it zero times (lote 0445).
INCLUDE_RE = re.compile(r'^[ \t]*#[ \t]*include[ \t]*"([^"]+)"', re.M)
INCLUDE_ANY_RE = re.compile(r'^[ \t]*#[ \t]*include\b')
INCLUDE_ANGLE_RE = re.compile(
    r'^[ \t]*#[ \t]*include[ \t]*<([^>]+)>')
# Labels attach to nodes AND properties (DTS spec 6.2/6.3), may sit
# on their own line, stack (a: b: node { }), and precede a reference
# or the root node (label: &ref { }, label: / { }).  Matching only
# the same-line "label: node {" form let a duplicate definition in
# any other form pass unseen (fail open), so recognise every form.
# The target is a lookahead: stacked labels each match in turn.
# Node/property names may carry , . _ - + @; property names may
# also carry # and ? (#address-cells, foo?bar -- dtc accepts a
# label on either and rejects a duplicate, so missing them
# here let a duplicate label on such a property pass unseen).
LABEL_RE = re.compile(
    r'(?<![\w&])([A-Za-z_][A-Za-z0-9_]*):'
    r'(?=[ \t\r\n]*(?:[A-Za-z_][A-Za-z0-9_]*:[ \t\r\n]*)*'
    r'(?:[A-Za-z0-9_,.\-+]+(?:@[0-9A-Za-z_,.\-+]+)?[ \t\r\n]*\{'
    r'|&[A-Za-z_][A-Za-z0-9_]*[ \t\r\n]*\{'
    r'|/[ \t\r\n]*\{'
    r'|[#?A-Za-z0-9_,.\-+]+[ \t\r\n]*(?:=|;)))')
STRING_RE = re.compile(r'"(?:[^"\\]|\\.)*"')
DIRECTIVE_RE = re.compile(
    r'^[ \t]*#[ \t]*(if|ifdef|ifndef|elif|else|endif)\b[ \t]*(.*?)[ \t]*$')
LITERAL_ZERO_RE = re.compile(r'^\(?[ \t]*0[ \t]*\)?$')
LITERAL_NONZERO_RE = re.compile(r'^\(?[ \t]*[1-9][0-9]*[ \t]*\)?$')


def _blank(m):
    return ''.join('\n' if c == '\n' else ' ' for c in m.group(0))


def strip_comments(text):
    # Blank comments but keep newlines so line numbers hold.
    # Single pass, string/char-literal aware: a comment marker inside
    # a literal (p = "/*";) is data, not a comment.  Regex stripping
    # blanked everything up to the next marker, hiding a duplicate
    # label defined after such a string (fail open; dtc rejects it).
    # Literals pass through verbatim (include names are read later);
    # an unterminated literal resyncs at the newline.
    out = []
    i, n = 0, len(text)
    state = None  # None | 'string' | 'char' | 'line' | 'block'
    while i < n:
        c = text[i]
        nxt = text[i + 1] if i + 1 < n else ''
        if state is None:
            if c == '"':
                state = 'string'
                out.append(c)
                i += 1
            elif c == "'":
                state = 'char'
                out.append(c)
                i += 1
            elif c == '/' and nxt == '*':
                state = 'block'
                out.append('  ')
                i += 2
            elif c == '/' and nxt == '/':
                state = 'line'
                out.append('  ')
                i += 2
            else:
                out.append(c)
                i += 1
        elif state in ('string', 'char'):
            out.append(c)
            i += 1
            if c == '\\' and i < n:
                out.append(text[i])
                i += 1
            elif c == ('"' if state == 'string' else "'") or c == '\n':
                state = None
        elif state == 'line':
            if c == '\n':
                # Backslash-newline splices lines in cpp, so the
                # comment continues on the next line.
                j = i - 1
                if j >= 0 and text[j] == '\r':
                    j -= 1
                out.append(c)
                i += 1
                if j < 0 or text[j] != '\\':
                    state = None
            else:
                out.append(' ')
                i += 1
        else:  # block comment
            if c == '*' and nxt == '/':
                out.append('  ')
                i += 2
                state = None
            else:
                out.append('\n' if c == '\n' else ' ')
                i += 1
    return ''.join(out)


def strip_dead(text):
    # Blank literal `#if 0` regions (the #else/#elif branch revives),
    # tracking nesting so a conditional inside a dead region cannot
    # revive it.  Unknown conditions count as live (fail closed: an
    # include there is counted, exactly as before).  Line count is
    # preserved.  Input must already have comments stripped.
    out = []
    # kind: if0 (dead, #else revives) | taken (live, #else dead) |
    # unknown (counted live) | nested (inside a dead region)
    stack = []  # [kind, parent_live, in_else]
    live = True
    for line in text.split('\n'):
        m = DIRECTIVE_RE.match(line)
        if m:
            kind, rest = m.group(1), m.group(2)
            if kind in ('if', 'ifdef', 'ifndef'):
                if not live:
                    stack.append(['nested', False, False])
                elif kind == 'if' and LITERAL_ZERO_RE.match(rest):
                    stack.append(['if0', True, False])
                    live = False
                elif kind == 'if' and LITERAL_NONZERO_RE.match(rest):
                    stack.append(['taken', True, False])
                else:
                    stack.append(['unknown', True, False])
            elif kind in ('elif', 'else') and stack:
                top = stack[-1]
                if top[0] == 'if0' and not top[2]:
                    if kind == 'else':
                        top[0] = 'unknown'
                        top[2] = True
                        live = top[1]
                    elif LITERAL_NONZERO_RE.match(rest):
                        top[0] = 'taken'
                        live = top[1]
                    elif not LITERAL_ZERO_RE.match(rest):
                        # #elif that is not literal 0 may be live:
                        # count it (fail closed).
                        top[0] = 'unknown'
                        live = top[1]
                elif top[0] == 'taken' and not top[2]:
                    top[2] = True
                    live = False
                elif top[0] == 'unknown':
                    top[2] = True
            elif kind == 'endif' and stack:
                live = stack.pop()[1]
            out.append(line if live else '')
            continue
        out.append(line if live else '')
    return '\n'.join(out)


def strip(text):
    # Comments + dead regions + strings (include names read before).
    return STRING_RE.sub(_blank, strip_dead(strip_comments(text)))


def main(argv):
    here = pathlib.Path(__file__).resolve()
    dtsdir = pathlib.Path(argv[1]) if len(argv) > 1 else (
        here.parent.parent / 'arch/arm64/boot/dts/mediatek')
    root_name = argv[2] if len(argv) > 2 else 'mt6899-rodin.dts'
    if not dtsdir.is_dir():
        print(f'FAIL: no such dts dir: {dtsdir}')
        return 1
    if not (dtsdir / root_name).is_file():
        print(f'FAIL: no such root dts: {dtsdir / root_name}')
        return 1

    errors = []
    expansion = []          # every inclusion, in order (dup detection)
    reachable = set()       # unique reachable files
    labels = defaultdict(list)  # label -> [(file, line), ...]

    def visit(name, stack):
        expansion.append(name)
        if name in stack:
            errors.append(f'include cycle: {" -> ".join(stack + [name])}')
            return
        path = dtsdir / name
        if not path.is_file():
            errors.append(f'missing include: {name} '
                          f'(from {stack[-1] if stack else root_name})')
            return
        reachable.add(name)
        raw = strip_dead(strip_comments(path.read_text()))
        text = STRING_RE.sub(_blank, raw)
        for m in LABEL_RE.finditer(text):
            line = text.count('\n', 0, m.start()) + 1
            labels[m.group(1)].append((name, line))
        for line in raw.splitlines():
            if not INCLUDE_ANY_RE.match(line):
                continue
            m = INCLUDE_RE.match(line)
            if m:
                visit(m.group(1), stack + [name])
                continue
            m = INCLUDE_ANGLE_RE.match(line)
            if m:
                # Angle includes are dt-bindings headers, unless
                # the basename is a fragment in this directory:
                # then cpp resolves it here and it is a real
                # (possibly duplicate) inclusion, not a header.
                base = pathlib.PurePosixPath(m.group(1)).name
                if (dtsdir / base).is_file():
                    visit(base, stack + [name])
                continue
            # Macro/other include form: unmodelled, fail closed
            # instead of counting the fragment zero times.
            errors.append(f'unparsed include in {name}: '
                          f'{line.strip()!r} (fail-closed)')

    visit(root_name, [])

    for name, count in sorted(Counter(expansion).items()):
        if count > 1:
            errors.append(f'duplicate include: {name} included {count}x')

    on_disk = {p.name for p in dtsdir.glob('*.dtsi')}
    orphans = sorted(on_disk - reachable)
    for name in orphans:
        # Name the labels it would collide with if re-included.
        text = strip((dtsdir / name).read_text())
        clash = sorted({m.group(1) for m in LABEL_RE.finditer(text)}
                       & set(labels))
        suffix = f' (labels also defined live: {", ".join(clash)})' \
            if clash else ''
        errors.append(f'orphan fragment not included: {name}{suffix}')

    dup_labels = {k: v for k, v in labels.items() if len(v) > 1}
    for label, sites in sorted(dup_labels.items()):
        where = ', '.join(f'{f}:{ln}' for f, ln in sites)
        errors.append(f'duplicate label: {label} defined at {where}')

    print(f'root={root_name} reachable={len(reachable)} '
          f'dtsi_on_disk={len(on_disk)} orphans={len(orphans)} '
          f'includes={len(expansion) - 1} '
          f'dup_includes={sum(1 for c in Counter(expansion).values() if c > 1)} '
          f'labels={len(labels)} dup_labels={len(dup_labels)}')
    if errors:
        for e in errors:
            print(f'FAIL: {e}')
        return 1
    print('PASS: no orphan fragments, no duplicate includes/labels')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
