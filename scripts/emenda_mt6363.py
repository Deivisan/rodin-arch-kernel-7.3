#!/usr/bin/env python3
"""Lane 38: fragmento vendor MT6363 (main 22abc02) -> shape upstream.

NAO-FLASHABLE/HW=0, staging, sem push. Transform deterministico e
fail-closed: qualquer ancora/set de rails diferente do medido na
main = erro, nao chute.

Fontes do shape:
- Binding upstream mediatek,mt6363-regulator.yaml (Linux 7.3.11
  pin 5e357b17): compatible mediatek,mt6363-regulator, reg
  obrigatorio, 35 rails (10 buck + 25 LDO), supplies
  vsys-*/vs1-ldo*/vs2-ldo*/vs3-ldo*/vsys-ldo1, nomes
  vio0p75/vrf0p9/vrf-io18, sem regulator-compatible, sem isink.
- Draft MFD upstream v12 (lore 2026-05-11, ainda nao mergeado):
  #address-cells=<1>, #size-cells=<0>, #interrupt-cells=<3>,
  regulators@30 reg=<0x30>. Driver regulator (mergeado) cria
  fwspec param_count=3 (usid, hwirq, LEVEL_HIGH), compativel com
  o dominio de 3 celulas do mtk-spmi-pmic, nao com as 2 celulas
  vendor do fragmento atual.
- Supplies internos vs{1,2,3}-ldo{1,2} ligados aos bucks vs1/vs2/vs3
  do proprio PMIC (descricao do binding upstream). Supplies
  vsys-* NAO ligados: nao ha provider vsys descrito na arvore;
  inventar phandle seria religar perigoso. Gate antes de enable.
- Tudo disabled (pmic + regulators), zero always-on/boot-on,
  nenhum consumidor ligado. reg=<0x30> vem do exemplo do draft
  v12 e segue NAO verificado em rodin: gate de enable, nao de dtc.
"""
import re
import sys

RENAME = {"vio075": "vio0p75", "vrf09": "vrf0p9", "vrfio18": "vrf-io18"}
DROP = {"isink-load"}  # sem descritor upstream (36 vendor -> 35)
INTERNAL_SUPPLIES = [
    ("vs1-ldo1", "mt6363_vs1"),
    ("vs1-ldo2", "mt6363_vs1"),
    ("vs2-ldo1", "mt6363_vs2"),
    ("vs2-ldo2", "mt6363_vs2"),
    ("vs3-ldo1", "mt6363_vs3"),
    ("vs3-ldo2", "mt6363_vs3"),
]
PROPS = ["regulator-name", "regulator-min-microvolt",
         "regulator-max-microvolt", "regulator-enable-ramp-delay",
         "regulator-allowed-modes"]


def parse_rails(text):
    body = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    rails = []
    for m in re.finditer(r"(mt6363_\w+): ([\w-]+) \{(.*?)\n\t\t\t\};",
                         body, flags=re.S):
        label, name, blk = m.groups()
        props = {}
        for p in PROPS:
            pm = re.search(rf"{p} = ([^;]+);", blk)
            if pm:
                props[p] = pm.group(1).strip()
        props["allow-set-load"] = "regulator-allow-set-load;" in blk
        rails.append((label, name, props))
    return rails


def transform(text):
    if 'compatible = "mediatek,mt6363";' not in text:
        raise ValueError("ancora compatible mt6363 ausente")
    if "regulator-always-on" in re.sub(r"/\*.*?\*/", "", text, flags=re.S):
        raise ValueError("always-on presente: recusando transformar")
    rails = parse_rails(text)
    names = [n for _, n, _ in rails]
    if len(rails) != 36 or len(set(names)) != 36:
        raise ValueError(f"esperado 36 rails vendor, achei {len(rails)}")
    out = [HEADER]
    for label, name, props in rails:
        if name in DROP:
            continue
        uname = RENAME.get(name, name)
        for p in PROPS:
            if p not in props:
                raise ValueError(f"{name}: prop {p} ausente")
        out.append(f"\t\t\t{label}: {uname} {{")
        for p in PROPS:
            out.append(f"\t\t\t\t{p} = {props[p]};")
        if props["allow-set-load"]:
            out.append("\t\t\t\tregulator-allow-set-load;")
        out.append("\t\t\t};")
    kept = [n for n in names if n not in DROP]
    if len(kept) != 35:
        raise ValueError(f"esperado 35 rails upstream, achei {len(kept)}")
    out.append(FOOTER)
    return "\n".join(out) + "\n"


HEADER = """// SPDX-License-Identifier: (GPL-2.0 OR MIT)
/*
 * MediaTek MT6363 main PMIC -- shape upstream (rodin, MT6899).
 * NAO-FLASHABLE, HW=0: offline dtc only. Sem flash/reboot/UFS.
 *
 * Gerado por emenda_mt6363.py (lane 38) do fragmento vendor da
 * main 22abc02 (36 rails) para o shape do binding upstream
 * mediatek,mt6363-regulator.yaml (7.3.11 pin 5e357b17) + draft
 * MFD v12: regulators@30 reg=<0x30> (exemplo do draft, NAO
 * verificado em rodin -- gate de enable), #address-cells=<1>,
 * #size-cells=<0>, #interrupt-cells=<3> (driver cria fwspec de
 * 3 celulas; as 2 celulas vendor nao servem ao dominio IRQ),
 * renames vio0p75/vrf0p9/vrf-io18, isink-load fora (sem
 * descritor upstream), sem regulator-compatible.
 *
 * Supplies internos vs{1,2,3}-ldo{1,2} ligados aos bucks
 * vs1/vs2/vs3. Supplies vsys-* NAO ligados: sem provider vsys
 * na arvore, nao inventar. Nenhum consumidor ligado, zero
 * always-on/boot-on, pmic e regulators disabled. Enable exige
 * dominio IRQ SPMI/PMIC registrado, vsys descrito, reg base
 * verificado e OK explicito do Deivison.
 *
 * Include AFTER mt6899.dtsi (define &spmi, disabled).
 */

&spmi {
\tmt6363: main-pmic@4 {
\t\tcompatible = "mediatek,mt6363";
\t\treg = <0x4 0>; /* <USID SPMI_USID> */
\t\tinterrupt-parent = <&spmi>;
\t\tinterrupts = <4 0 4>; /* USID, peripheral, LEVEL_HIGH */
\t\tinterrupt-controller;
\t\t#interrupt-cells = <3>;
\t\t#address-cells = <1>;
\t\t#size-cells = <0>;
\t\tstatus = "disabled";

\t\tregulators@30 {
\t\t\tcompatible = "mediatek,mt6363-regulator";
\t\t\treg = <0x30>;
\t\t\tstatus = "disabled";
\t\t\tvs1-ldo1-supply = <&mt6363_vs1>;
\t\t\tvs1-ldo2-supply = <&mt6363_vs1>;
\t\t\tvs2-ldo1-supply = <&mt6363_vs2>;
\t\t\tvs2-ldo2-supply = <&mt6363_vs2>;
\t\t\tvs3-ldo1-supply = <&mt6363_vs3>;
\t\t\tvs3-ldo2-supply = <&mt6363_vs3>;
"""

FOOTER = """\t\t};
\t};
};"""

if __name__ == "__main__":
    sys.stdout.write(transform(open(sys.argv[1]).read()))
