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
# directory and are ignored.  Comments are stripped before parsing so
# a commented-out include or label never counts.
import pathlib
import re
import sys
from collections import Counter, defaultdict

INCLUDE_RE = re.compile(r'^[ \t]*#[ \t]*include[ \t]+"([^"]+)"', re.M)
# label: node-name[@unit] {   (node names may carry , . _ - + @)
LABEL_RE = re.compile(
    r'(?<![\w&])([A-Za-z_][A-Za-z0-9_]*):[ \t]*'
    r'[A-Za-z0-9_,.\-+]+(?:@[0-9A-Za-z_,.\-+]+)?[ \t]*\{')
BLOCK_COMMENT_RE = re.compile(r'/\*.*?\*/', re.S)
LINE_COMMENT_RE = re.compile(r'//[^\n]*')
STRING_RE = re.compile(r'"(?:[^"\\]|\\.)*"')


def _blank(m):
    return ''.join('\n' if c == '\n' else ' ' for c in m.group(0))


def strip_comments(text):
    # Blank comments but keep newlines so line numbers hold.
    return LINE_COMMENT_RE.sub(_blank, BLOCK_COMMENT_RE.sub(_blank, text))


def strip(text):
    # Comments + strings (include names must be read before this).
    return STRING_RE.sub(_blank, strip_comments(text))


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
        raw = strip_comments(path.read_text())
        text = STRING_RE.sub(_blank, raw)
        for m in LABEL_RE.finditer(text):
            line = text.count('\n', 0, m.start()) + 1
            labels[m.group(1)].append((name, line))
        for inc in INCLUDE_RE.findall(raw):
            visit(inc, stack + [name])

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
