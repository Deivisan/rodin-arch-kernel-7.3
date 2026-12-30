#!/usr/bin/env python3
"""Lane 08: auditoria compatibles/bindings (somente leitura de texto DTS).

Uso: check_compatibles.py <dir-dts> [--json]
Nao inventa binding: sem Documentation/devicetree/bindings na arvore,
classifica compatible por forma e por fallback, nao por existencia upstream.
Saida: achados ERROR/WARN/INFO agrupados; exit 1 se houver ERROR.
"""
import json, re, sys
from collections import Counter, defaultdict
from pathlib import Path

GENERIC = {"simple-bus", "syscon", "fixed-clock", "shared-dma-pool",
           "simple-mfd", "arm,psci-1.0", "arm,gic-v3", "arm,armv8",
           "arm,armv8-timer", "arm,idle-state"}
SINGULAR = {"reg-name": "reg-names", "clock-name": "clock-names",
            "interrupt-name": "interrupt-names", "phy-name": "phy-names",
            "dma-name": "dma-names", "reset-name": "reset-names",
            "power-domain-name": "power-domain-names"}
COMPAT_RE = re.compile(r'^[a-z0-9][a-z0-9-]*,[a-z0-9][a-z0-9._+-]*$')
PROP_RE = re.compile(r'^\s*([#a-zA-Z][\w,.-]*)\s*(?:=|;)')
NODE_RE = re.compile(r'^\s*(?:[\w-]+:\s*)?([\w@.,-]+)\s*\{\s*$')

def strip_comments(text):
    text = re.sub(r'/\*.*?\*/', lambda m: '\n' * m.group(0).count('\n'),
                  text, flags=re.S)
    return re.sub(r'//[^\n]*', '', text)

def parse(path):
    """Retorna nos: dict(file,line,name,props{name:(line,valor)},children)."""
    lines = strip_comments(path.read_text(errors='replace')).splitlines()
    root = dict(name='<root>', line=0, props={}, children=[], parent=None, dup_props=[])
    stack, pending = [root], ''
    for i, raw in enumerate(lines, 1):
        line = (pending + ' ' + raw.strip()) if pending else raw.strip()
        pending = ''
        if not line or line.startswith(('#include', '/dts-v1/', '/plugin/')):
            continue
        if line.endswith('};') or line == '};':
            if len(stack) > 1: stack.pop()
            continue
        m = NODE_RE.match(line)
        if m and '=' not in line:
            node = dict(name=m.group(1), line=i, props={}, children=[],
                        parent=stack[-1], dup_props=[])
            stack[-1]['children'].append(node); stack.append(node); continue
        if line.endswith('{'):  # no com rotulo/&ref numa linha so
            node = dict(name=line[:-1].strip(), line=i, props={},
                        children=[], parent=stack[-1], dup_props=[])
            stack[-1]['children'].append(node); stack.append(node); continue
        if '=' in line and not line.endswith(';'):
            pending = line; continue  # propriedade multilinha
        m = PROP_RE.match(line)
        if m:
            val = line.split('=', 1)[1].strip().rstrip(';') if '=' in line else ''
            if m.group(1) in stack[-1]['props']:
                stack[-1]['dup_props'].append((m.group(1), i))
            stack[-1]['props'][m.group(1)] = (i, val)
    return root

def walk(node):
    yield node
    for c in node['children']:
        yield from walk(c)

def strings(val):
    return re.findall(r'"([^"]*)"', val)

def cells(val):
    m = re.search(r'<\s*(\d+)\s*>', val or '')
    return int(m.group(1)) if m else None

def reg_tuples(node):
    """N. de tuplas reg usando #address/#size-cells do pai (default 2/1)."""
    if 'reg' not in node['props'] or node['parent'] is None:
        return None
    p = node['parent']['props']
    a = cells(p.get('#address-cells', (0, ''))[1])
    s = cells(p.get('#size-cells', (0, ''))[1])
    # fragmento .dtsi entra sob soc/root 2/2 desta arvore
    a, s = (2 if a is None else a), (2 if s is None else s)
    vals = re.findall(r'<([^>]*)>', node['props']['reg'][1])
    n = sum(len(v.split()) for v in vals)
    if a + s == 0 or n % (a + s):
        return ('irregular', n, a, s)
    return n // (a + s)

def audit(dts_dir):
    findings, compat_nodes, vendor_props = [], defaultdict(list), Counter()
    singular_props, files = Counter(), sorted(
        list(Path(dts_dir).glob('*.dts')) + list(Path(dts_dir).glob('*.dtsi')))
    def add(sev, kind, f, line, msg):
        findings.append(dict(sev=sev, kind=kind, file=f, line=line, msg=msg))
    if not files:
        # lote0437: diretorio vazio/inexistente (typo no caminho)
        # audita zero arquivos e saia PASS rc=0 -- fail-open.
        add('ERROR', 'sem-arquivos-dts', str(dts_dir), 0,
            'nenhum .dts/.dtsi no diretorio: nada auditado, '
            'nao e PASS')
    for path in files:
        for node in walk(parse(path)):
            props, f = node['props'], path.name
            for name, line in node.get('dup_props', []):
                add('ERROR', 'prop-duplicada', f, line,
                    f'{node["name"]}: propriedade "{name}" duplicada '
                    f'no mesmo no (dtc rejeita; valor anterior '
                    f'escondido da auditoria)')
            for name, (line, val) in props.items():
                if ',' in name:
                    vendor_props[name] += 1
                if '_' in name:
                    singular_props[name] += 1
                if name in SINGULAR:
                    add('ERROR', 'singular-prop', f, line,
                        f'{node["name"]}: "{name}" singular, padrao e '
                        f'"{SINGULAR[name]}" (driver/binding le o plural)')
            if 'compatible' in props:
                line, val = props['compatible']
                comps = strings(val)
                if not re.fullmatch(r'"[^"]*"(\s*,\s*"[^"]*")*',
                                     val.strip()):
                    # compatible tem de ser lista de strings; celula,
                    # booleano ou mistura nao casa binding/driver e
                    # antes passava sem nenhum achado (fail-open).
                    add('ERROR', 'compatible-nao-string', f, line,
                        f'{node["name"]}: compatible nao e lista de '
                        f'strings: {val.strip()!r}')
                for c in comps:
                    compat_nodes[c].append(f'{f}:{line}')
                    if c in GENERIC:
                        continue
                    if any(ch.isspace() for ch in c):
                        # Sem fallback espacado: vendor "mediatek, mdla-rv"
                        # nao casa binding/driver; so a forma normalizada.
                        add('ERROR', 'compatible-space', f, line,
                            f'"{c}" tem whitespace: normalizar sem '
                            f'fallback espacado')
                    elif not COMPAT_RE.match(c):
                        add('ERROR', 'compatible-form', f, line,
                            f'"{c}" fora de vendor,model minusculo')
                    elif '_' in c.split(',', 1)[1]:
                        add('WARN', 'compatible-underscore', f, line,
                            f'"{c}" model com "_" (convencao upstream: "-")')
                if len(comps) != len(set(comps)):
                    add('ERROR', 'compatible-dup', f, line,
                        f'duplicata em {comps}')
                if comps and all(c not in GENERIC for c in comps) \
                        and len(comps) == 1:
                    add('INFO', 'compatible-sem-fallback', f, line,
                        f'{node["name"]}: so "{comps[0]}", sem fallback '
                        f'generico; exige binding+driver exatos')
            a, s = '#address-cells' in props, '#size-cells' in props
            if a != s and 'interrupt-controller' not in props:
                line = props['#address-cells' if a else '#size-cells'][0]
                add('WARN', 'cells-unpaired', f, line,
                    f'{node["name"]}: so {"#address" if a else "#size"}-cells '
                    f'(ok so p/ interrupt-map/child sem reg)')
            if a and s and not node['children'] and 'ranges' not in props \
                    and 'dma-ranges' not in props \
                    and cells(props['#size-cells'][1]) != 0 \
                    and 'interrupt-controller' not in props:
                add('WARN', 'cells-leaf', f, props['#address-cells'][0],
                    f'{node["name"]}: #address/#size-cells em no folha '
                    f'sem filhos/ranges (inutil, cheiro de copia vendor)')
            if 'reg-names' in props:
                line, val = props['reg-names']
                names, tuples = strings(val), reg_tuples(node)
                if isinstance(tuples, tuple):
                    add('ERROR', 'reg-irregular', f, line,
                        f'{node["name"]}: reg {tuples[1]} celulas nao divide '
                        f'por addr+size={tuples[2]}+{tuples[3]} do pai')
                elif tuples is not None and tuples != len(names):
                    add('ERROR', 'reg-names-count', f, line,
                        f'{node["name"]}: {len(names)} reg-names p/ '
                        f'{tuples} tuplas reg')
                if len(set(names)) != len(names):
                    add('ERROR', 'reg-names-dup', f, line,
                        f'{node["name"]}: reg-names duplicado {names}')
    return files, findings, compat_nodes, vendor_props, singular_props

def main():
    dts_dir = sys.argv[1] if len(sys.argv) > 1 else '.'
    files, findings, comps, vendor, under = audit(dts_dir)
    if '--json' in sys.argv:
        print(json.dumps(dict(files=len(files), findings=findings,
              compatibles={k: len(v) for k, v in sorted(comps.items())},
              vendor_props=dict(vendor.most_common()),
              underscore_props=dict(under.most_common())), indent=1))
    else:
        by = Counter((x['sev'], x['kind']) for x in findings)
        print(f'arquivos={len(files)} compatibles_unicos={len(comps)} '
              f'nos_com_compatible={sum(len(v) for v in comps.values())}')
        for (sev, kind), n in sorted(by.items()):
            print(f'{sev:5} {kind:26} {n}')
        for x in findings:
            if x['sev'] != 'INFO':
                print(f"{x['sev']} {x['file']}:{x['line']} {x['msg']}")
        print('vendor-props:', dict(vendor.most_common()))
        print('underscore-props:', dict(under.most_common()))
    return 1 if any(x['sev'] == 'ERROR' for x in findings) else 0

if __name__ == '__main__':
    sys.exit(main())
