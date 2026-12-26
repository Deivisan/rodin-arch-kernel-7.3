#!/usr/bin/env python3
"""Teste sintetico do checker lane 08 (sem tocar na worktree)."""
import subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent / 'scripts'
BAD = """
/ {
    #address-cells = <2>;
    #size-cells = <2>;
    a: a@1000 {
        compatible = "mediatek, spaced";
        reg = <0 0x1000 0 0x100>;
        reg-name = "only";
    };
    b: b@2000 {
        compatible = "NoVendor";
        reg = <0 0x2000 0 0x100>, <0 0x3000 0 0x100>;
        reg-names = "one";
        #address-cells = <2>;
    };
};
"""
GOOD = """
/ {
    #address-cells = <2>;
    #size-cells = <2>;
    a: a@1000 {
        compatible = "mediatek,spaced";
        reg = <0 0x1000 0 0x100>;
        reg-names = "only";
    };
    intc: interrupt-controller {
        interrupt-controller;
        #address-cells = <0>;
        #interrupt-cells = <1>;
    };
};
"""

def run(text):
    with tempfile.TemporaryDirectory() as d:
        Path(d, 'x.dtsi').write_text(text)
        r = subprocess.run([sys.executable, str(HERE / 'check-rodin-compatibles.py'), d],
                           capture_output=True, text=True, timeout=15)
        return r.returncode, r.stdout

rc, out = run(BAD)
assert rc == 1, out
for kind in ('compatible-space', 'singular-prop', 'compatible-form',
             'reg-names-count', 'cells-unpaired'):
    assert kind in out, (kind, out)
rc, out = run(GOOD)
assert rc == 0, out
assert 'compatible-space' not in out, out
assert 'cells-unpaired' not in out, out
# fallback espacado apos forma normalizada: proibido (lane08 sem fallback)
rc, out = run(GOOD.replace('"mediatek,spaced"',
                           '"mediatek,spaced", "mediatek, spaced"'))
assert rc == 1 and 'compatible-space' in out, out
# duplicata exata tambem e erro
rc, out = run(GOOD.replace('"mediatek,spaced"',
                           '"mediatek,spaced", "mediatek,spaced"'))
assert rc == 1 and 'compatible-dup' in out, out
print('PASS test_check_compatibles (bad=5 kinds, good=exit0, '
      'fallback-espacado=exit1, dup=exit1)')
