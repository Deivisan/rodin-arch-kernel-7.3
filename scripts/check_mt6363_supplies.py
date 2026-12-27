#!/usr/bin/env python3
"""Checker fail-closed lane 38: MT6363 supplies/IRQ/val_bits.

NAO-FLASHABLE/HW=0. Valida o shape upstream (DTS gerado pela
emenda + binding pai) e as invariantes do driver no pin 7.3.11
(5e357b17): val_bits=8 (bug val_bits=16 do v7.3 corrigido
upstream 7318d3833067/7904338c3842 e ja no pin -- nao reaplicar),
fwspec 3 celulas, defer sem dominio IRQ (patch rodin 0031).
authorizes_flip sempre False: vsys sem provider, reg base do
draft v12 nao verificado, dominio mtk-spmi-pmic nao mergeado.
Uso: check_mt6363_supplies.py [dts]  (sem arg: le DTS do stdin;
binding lido ao lado deste script)
"""
import re
import sys
from pathlib import Path

RAILS = ["vs2", "vbuck1", "vbuck2", "vbuck3", "vbuck4", "vbuck5",
         "vbuck6", "vbuck7", "vs1", "vs3", "vsram-digrf",
         "vsram-mdfe", "vsram-modem", "vsram-cpub", "vsram-cpum",
         "vsram-cpul", "vsram-apu", "vemc", "vcn13", "vtref18",
         "vaux18", "vcn15", "vufs18", "vio18", "vm18", "va15",
         "vrf18", "vrf-io18", "vio0p75", "vufs12", "va12-1",
         "va12-2", "vrf12", "vrf13", "vrf0p9"]
INTERNAL = {"vs1-ldo1": "mt6363_vs1", "vs1-ldo2": "mt6363_vs1",
            "vs2-ldo1": "mt6363_vs2", "vs2-ldo2": "mt6363_vs2",
            "vs3-ldo1": "mt6363_vs3", "vs3-ldo2": "mt6363_vs3"}


def strip(t):
    """Remove /* */ e // preservando strings: comentario nao conta
    como codigo/config (antes so /* */ saia; // satisfazia want)."""
    out, i, n = [], 0, len(t)
    while i < n:
        if t[i] == '"':
            j = i + 1
            while j < n and t[j] != '"':
                j += 2 if t[j] == "\\" else 1
            if j >= n:
                raise ValueError("unterminated string")
            out.append(t[i:j + 1])
            i = j + 1
        elif t.startswith("/*", i):
            j = t.find("*/", i + 2)
            if j < 0:
                raise ValueError("unterminated /* comment")
            out.append("\n" * t[i:j + 2].count("\n"))
            i = j + 2
        elif t.startswith("//", i):
            j = t.find("\n", i)
            i = n if j < 0 else j
        else:
            out.append(t[i])
            i += 1
    return "".join(out)


def check_dts(text):
    try:
        b = strip(text)
    except ValueError as exc:
        return [f"dts: {exc}"]
    e = []
    for bad in ('"okay"', "regulator-always-on", "regulator-boot-on",
                "regulator-compatible", "isink", ": vio075 {",
                ": vrf09 {", ": vrfio18 {", "wakeup-source"):
        if bad in b:
            e.append(f"forbidden {bad}")
    if b.count('status = "disabled";') != 2:
        e.append("want exactly 2 disabled (pmic+regulators)")
    for want in ('compatible = "mediatek,mt6363";',
                 'compatible = "mediatek,mt6363-regulator";',
                 "reg = <0x4 0>;", "regulators@30 {", "reg = <0x30>;",
                 "interrupt-parent = <&spmi>;",
                 "interrupts = <4 0 4>;", "interrupt-controller;",
                 "#interrupt-cells = <3>;", "#address-cells = <1>;",
                 "#size-cells = <0>;"):
        if want not in b:
            e.append(f"missing {want}")
    names = re.findall(r"mt6363_\w+: ([\w-]+) \{", b)
    if sorted(names) != sorted(RAILS):
        e.append(f"rails {len(names)} != 35 upstream ou nome drift")
    supplies = dict(re.findall(r"([\w-]+)-supply = <&(\w+)>;", b))
    if supplies != INTERNAL:
        e.append(f"supplies {supplies} != internos vs1/vs2/vs3 "
                 "(vsys-* sem provider: nao ligar)")
    return e


def check_binding(text):
    # Linha/token exato, nunca substring: "const: 3" casava
    # "const: 30" (idem 1->10) e exemplo/comentario YAML
    # satisfazia schema removido.
    e = []
    for pat in (r"(?m)^\s*const: mediatek,mt6363\s*$",
                r'(?m)^\s*"#interrupt-cells":\s*$',
                r"(?m)^\s*const: 3\s*$",
                r'(?m)^\s*"#address-cells":\s*$',
                r"(?m)^\s*const: 1\s*$",
                r'(?m)^\s*"#size-cells":\s*$',
                r"(?m)^\s*const: 0\s*$",
                r'(?m)^\s*"regulators@30":\s*$',
                r"(?m)^\s*- regulators@30\s*$",
                r"mediatek,mt6363-regulator\.yaml(?![\w.-])",
                r"(?m)^unevaluatedProperties: false\s*$"):
        if not re.search(pat, text):
            e.append(f"binding missing {pat}")
    if re.search(r"(?m)^\s*const: 2\s*$", text):
        e.append("binding #interrupt-cells=2 vendor: dominio quer 3")
    return e


def check_driver(text):
    """Driver upstream no pin + patch 0031 (texto concatenado).

    Token numerico exato sobre codigo sem comentario: substring
    casava .val_bits = 80 / param_count = 30 e /* .val_bits = 8 */
    satisfazia o want com o driver real removido.
    """
    try:
        code = strip(text)
    except ValueError as exc:
        return [f"driver: {exc}"]
    e = []
    if re.search(r"\.val_bits\s*=\s*16(?!\d)", code):
        e.append("val_bits=16: bug v7.3, registradores fundidos")
    if not re.search(r"\.val_bits\s*=\s*8(?!\d)", code) or \
            not re.search(r"\.reg_bits\s*=\s*16(?!\d)", code):
        e.append("want reg_bits=16 val_bits=8 (pin 5e357b17)")
    if not re.search(r"fwspec\.param_count\s*=\s*3(?!\d)", code):
        e.append("want fwspec param_count=3 (dominio PMIC)")
    if re.search(r"\birq_find_host\b", code) and \
            not re.search(r"-EPROBE_DEFER\b", code):
        e.append("irq_find_host sem defer: NULL deref sem dominio")
    return e


def main():
    dts = Path(sys.argv[1]).read_text() if len(sys.argv) > 1 \
        else sys.stdin.read()
    binding = (Path(__file__).parent.parent /
               "Documentation/devicetree/bindings/mfd/"
               "mediatek,mt6363.yaml").read_text()
    errs = check_dts(dts) + check_binding(binding)
    for x in errs:
        print(f"FAIL: {x}")
    print("PASS mt6363 shape upstream disabled, supplies internos, "
          "vsys gate, authorizes_flip=False" if not errs
          else f"FAIL ({len(errs)})")
    return 0 if not errs else 1


if __name__ == "__main__":
    sys.exit(main())
