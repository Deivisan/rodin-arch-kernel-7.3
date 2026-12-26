#!/usr/bin/env python3
"""Emenda lane 46: fragmento mt6368/mt6685 cells=3 (fail-closed).

Le o mt6899.dtsi local (arg), extrai verbatim os 23 rails do
mt6368 e o no RTC do mt6685, e emite DTS standalone p/ dtc com:
#interrupt-cells=<3> (spmi/mt6685/mt6368), tudo disabled, zero
always-on/boot-on, nenhum *-supply, nenhum reg inventado
(regulators{} sem @/reg; mt6685 sem regulators/interrupts).
Spec legado do RTC <0x9 0> preservado e sinalizado como gate
(traducao p/ 3 celulas sem fonte = invencao). NAO-FLASHABLE.
Uso: emenda_mt6368_mt6685.py <mt6899.dtsi> > fragmento.dts
"""
import re
import sys
from pathlib import Path

RAILS = ["vbuck1", "vbuck2", "vbuck3", "vbuck4", "vbuck5",
         "vbuck6", "vusb", "vaux18", "vrf13-aif", "vrf18-aif",
         "vant18", "vibr", "vio28", "vfp", "vtp", "vmch", "vmc",
         "vaud18", "vcn33-1", "vcn33-2", "vefuse",
         "vmch-eint-high", "vmch-eint-low"]


def block(text, start):
    """Bloco {...}; a partir do indice de '{' apos start."""
    j = text.index("{", start)
    depth = 0
    for k in range(j, len(text)):
        if text[k] == "{":
            depth += 1
        elif text[k] == "}":
            depth -= 1
            if depth == 0:
                return text[j + 1:k]
    raise ValueError("bloco nao fechado")


def dedent(body, tabs):
    out = []
    for line in body.splitlines():
        out.append(line[tabs:] if line.startswith("\t" * tabs)
                   else line.lstrip("\t"))
    return "\n".join(out).strip("\n")


def emenda(text):
    if 'compatible = "mediatek,mt6368";' not in text:
        raise ValueError("mt6368 ausente na fonte")
    if 'compatible = "mediatek,mt6685";' not in text:
        raise ValueError("mt6685 ausente na fonte")
    for bad in ("regulator-always-on", "regulator-boot-on"):
        # comentarios podem citar; so propriedade fora de comentario
        bare = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
        if re.search(rf"^\s*{bad};", bare, flags=re.M):
            raise ValueError(f"{bad} presente na fonte: nao copiar")
    i = text.index("second-pmic@5")
    regs = dedent(block(text, text.index("regulators {", i)), 4)
    names = re.findall(r"mt6368_\w+: ([\w-]+) \{", regs)
    if names != RAILS:
        raise ValueError(f"rails {names} != 23 esperados")
    if "-supply" in regs:
        raise ValueError("supply no bloco regulators: nao ligar")
    j = text.index("mt6685_rtc: mt6685_rtc {")
    rtc = dedent(block(text, j), 4)
    for want in ('compatible = "mediatek,mt6685-rtc";',
                 "interrupts = <0x9 0>;", "base = <0x580>;",
                 'status = "disabled";'):
        if rtc.count(want) < 1:
            raise ValueError(f"rtc sem {want}")
    if '"okay"' in regs or '"okay"' in rtc:
        raise ValueError("okay na fonte: recusar")
    return f"""/dts-v1/;
/*
 * Lane 46: mt6368/mt6685 bindings proprios, IRQ 3 celulas.
 * NAO-FLASHABLE, HW=0, tudo disabled, zero always-on.
 * Rails mt6368 (23) e RTC mt6685 verbatim do mt6899.dtsi
 * local; regulators{{}} sem reg/compatible (base sem fonte
 * primaria: gate), mt6685 sem regulators/interrupts
 * inventados, spec RTC legado <0x9 0> = gate de traducao.
 */
/ {{
\t#address-cells = <2>;
\t#size-cells = <2>;

\tspmi: spmi@1cc04000 {{
\t\tcompatible = "mediatek,mt6899-spmi";
\t\treg = <0 0x1cc04000 0 0x8ff>;
\t\t#address-cells = <2>;
\t\t#size-cells = <0>;
\t\tinterrupt-controller;
\t\t#interrupt-cells = <3>;
\t\tstatus = "disabled";

\t\tmt6685_mfd: mt6685@9 {{
\t\t\tcompatible = "mediatek,mt6685";
\t\t\treg = <0x9 0>;
\t\t\tinterrupt-controller;
\t\t\t#interrupt-cells = <3>;
\t\t\tstatus = "disabled";

\t\t\tmt6685_rtc: mt6685_rtc {{
{rtc}
\t\t\t}};
\t\t}};

\t\tmt6368: second-pmic@5 {{
\t\t\tcompatible = "mediatek,mt6368";
\t\t\treg = <0x5 0>;
\t\t\tinterrupt-parent = <&spmi>;
\t\t\tinterrupts = <5 0 4>;
\t\t\tinterrupt-controller;
\t\t\t#interrupt-cells = <3>;
\t\t\tstatus = "disabled";

\t\t\tregulators {{
{regs}
\t\t\t}};
\t\t}};
\t}};
}};
"""


if __name__ == "__main__":
    src = Path(sys.argv[1]).read_text()
    try:
        sys.stdout.write(emenda(src))
    except ValueError as exc:
        print(f"FAIL emenda: {exc}", file=sys.stderr)
        sys.exit(1)
