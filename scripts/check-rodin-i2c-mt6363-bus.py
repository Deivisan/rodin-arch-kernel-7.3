#!/usr/bin/env python3
# Fail-closed: fronteira I2C x MT6363 (rodin 7.3, NAO-FLASHABLE HW=0).
# MT6363 e o PMIC principal em SPMI (main-pmic@4 sob &spmi), NUNCA
# filho I2C; os barramentos mt6899-i2c descritos sao i2c0/5/6/10
# (i2c5 = MT6375 charger/gauge, i2c10 = fuel-gauge + charge pumps,
# todos disabled). O checker i2c/spi existente pinna compat/IRQ/
# endereco principal e contem-check de clocks, mas a DEFINICAO do
# barramento nao tem allowlist: clock-frequency inventada (sem
# fonte vendor nestes 4 buses), clock-div trocado, range DMA do
# reg alterado/removido, clock-names invertido (driver resolve
# "main"/"dma" por nome), resets/dmas e *-supply=<&mt6363_*> num
# filho I2C passavam rc=0. Este gate pinna a superficie exata.
# Lote 0452: override fora da definicao tambem reabria sem leitura
# (`&i2c5 {status="okay"}` no i2c-spi, `&mt6363 {status="okay"}` no
# mt6363); nos 4 fragmentos, override de bus/MT6363 so vazio
# (filhos auditados) ou disabled-only, e path-merge/overlay/
# delete reprova sempre.
# Uso: check_i2c_mt6363_bus.py [dir-com-fragmentos]  (default: ./src)
import pathlib, re, sys

# label: (node, reg, irq, clocks) -- vendor, mt6899-i2c-spi.dtsi
BUSES = {
    "i2c0": ("i2c@11d00000", "<0 0x11d00000 0 0x1000>, <0 0x11300200 0 0x80>",
             "<0 564 4>", "<&imp_iic_wrap_s_clk 1>, <&pericfg_ao_clk 38>"),
    "i2c5": ("i2c@11f01000", "<0 0x11f01000 0 0x1000>, <0 0x11300680 0 0x80>",
             "<0 569 4>", "<&imp_iic_wrap_n_clk 3>, <&pericfg_ao_clk 38>"),
    "i2c6": ("i2c@11e00000", "<0 0x11e00000 0 0x1000>, <0 0x11300700 0 0x80>",
             "<0 570 4>", "<&imp_iic_wrap_w_clk 1>, <&pericfg_ao_clk 38>"),
    "i2c10": ("i2c@11280000", "<0 0x11280000 0 0x1000>, <0 0x11300c00 0 0x80>",
              "<0 574 4>", "<&imp_iic_wrap_c_clk 1>, <&pericfg_ao_clk 38>"),
}
BUS_PROPS = {"compatible", "reg", "reg-names", "interrupts", "clocks",
             "clock-names", "clock-div", "#address-cells",
             "#size-cells", "status"}
WRAPS = {  # label: (node, compatible, reg)
    "imp_iic_wrap_c_clk": ("syscon@11284000", "mediatek,mt6899-imp_iic_wrap_c", "<0 0x11284000 0 0x1000>"),
    "imp_iic_wrap_s_clk": ("syscon@11d03000", "mediatek,mt6899-imp_iic_wrap_s", "<0 0x11d03000 0 0x1000>"),
    "imp_iic_wrap_w_clk": ("syscon@11e01000", "mediatek,mt6899-imp_iic_wrap_w", "<0 0x11e01000 0 0x1000>"),
    "imp_iic_wrap_n_clk": ("syscon@11f02000", "mediatek,mt6899-imp_iic_wrap_n", "<0 0x11f02000 0 0x1000>"),
}
# label: (bus, node, compatible, reg) -- filhos de potencia i2c5/i2c10
CHILDREN = {
    "mt6375": ("i2c5", "pmic@34", "mediatek,mt6375", "<0x34>"),
    "fuel_gauge": ("i2c10", "fuel-gauge@55", "ti,bq28z610", "<0x55>"),
    "charge_pump_bq25985": ("i2c10", "charge-pump@6e", "ti,bq25985", "<0x6e>"),
    "charge_pump_sc858x": ("i2c10", "charge-pump@6f", "sc,sc858x-standalone", "<0x6f>"),
}
SUBCHILDREN = {  # label: (pai, node, compatible)
    "mt6375_chg": ("mt6375", "charger", "mediatek,mt6375-chg"),
    "mt6375_gauge": ("mt6375", "gauge", "mediatek,mt6375-gauge"),
}
NODE_RE = re.compile(r'^(?:([A-Za-z0-9_]+)\s*:\s*)?(&?[A-Za-z0-9_,.@/-]+)\s*\{$')
PROP_RE = re.compile(r'^([A-Za-z0-9_,.#-]+)\s*(?:=\s*(.*))?$', re.S)


def strip_comments(text):
    text = re.sub(r"/\*.*?\*/", lambda m: "\n" * m.group(0).count("\n"),
                  text, flags=re.S)
    return re.sub(r"//[^\n]*", "", text)


def parse(text):
    nodes, stack, buf = [], [], ""
    for tok in re.findall(r'"(?:[^"\\]|\\.)*"|[{};]|[^{};"]+', text):
        if tok == "{":
            m = NODE_RE.match(re.sub(r"\s+", " ", buf).strip() + " {")
            buf = ""
            node = {"label": None, "name": "?", "props": {},
                    "parent": stack[-1] if stack else None}
            if m:
                node["label"], node["name"] = m.group(1), m.group(2)
                if node["name"].startswith("&"):
                    node["label"] = node["name"][1:]
            nodes.append(node); stack.append(node)
        elif tok == "}":
            buf = ""
            if stack: stack.pop()
        elif tok == ";":
            if stack:
                m = PROP_RE.match(re.sub(r"\s+", " ", buf).strip())
                if m:
                    stack[-1]["props"][m.group(1)] = (m.group(2) or "").strip()
            buf = ""
        else:
            buf += tok
    return nodes


def main():
    base = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else (
        pathlib.Path(__file__).resolve().parent / "src")
    frags = {}
    for name in ("mt6899-i2c-spi.dtsi", "mt6899-charger-battery.dtsi",
                 "mt6899-mt6363.dtsi", "mt6899-rodin.dts"):
        p = base / name
        if not p.is_file():
            print(f"FAIL: fragmento ausente: {p}"); return 1
        frags[name] = strip_comments(p.read_text())
    fails = []
    bus_nodes = parse(frags["mt6899-i2c-spi.dtsi"])
    chg_nodes = parse(frags["mt6899-charger-battery.dtsi"])
    pmic_nodes = parse(frags["mt6899-mt6363.dtsi"])
    board_nodes = parse(frags["mt6899-rodin.dts"])

    # Lote 0452: one() so olha a definicao; override `&i2c5` no
    # proprio i2c-spi e `&mt6363` no proprio mt6363 reabriam o no
    # com rc=0. Regra generica nos 4 fragmentos: override de
    # bus/MT6363 so vazio (filhos auditados, charger) ou
    # disabled-only (placa); path-merge/overlay/delete, que o
    # parser de definicao nao enxerga, reprova sempre.
    protected = set(BUSES) | {"mt6363"}
    merge_toks = (r"&\{", r"__overlay__", r"target-path\s*=",
                  r"/delete-(?:node|property)/",
                  r"target\s*=\s*<&(?:"
                  + "|".join(sorted(protected)) + r")>")
    for fname, nodes in (("mt6899-i2c-spi.dtsi", bus_nodes),
                         ("mt6899-charger-battery.dtsi", chg_nodes),
                         ("mt6899-mt6363.dtsi", pmic_nodes),
                         ("mt6899-rodin.dts", board_nodes)):
        for nd in nodes:
            if nd["name"].startswith("&") \
                    and nd["label"] in protected \
                    and nd["props"] not in ({},
                                            {"status": '"disabled"'}):
                fails.append(f"{fname}: override &{nd['label']} com "
                             f"props {nd['props']} (so vazio/filhos "
                             "ou disabled-only; reabrir exige flip "
                             "deliberado)")
        for tok in merge_toks:
            if re.search(tok, frags[fname]):
                fails.append(f"{fname}: forma de merge proibida "
                             f"{tok!r} (path-merge/overlay reabre "
                             "bus/MT6363 sem passar pela definicao)")

    def one(nodes, label, where):
        got = [n for n in nodes if n["label"] == label
               and not n["name"].startswith("&")]
        if len(got) != 1:
            fails.append(f"{label}: {len(got)} definicoes em {where}, quer 1")
            return None
        return got[0]

    for label, (name, reg, irq, clocks) in BUSES.items():
        nd = one(bus_nodes, label, "i2c-spi")
        if nd is None: continue
        p = nd["props"]
        exact = {"compatible": '"mediatek,mt6899-i2c"', "reg": reg,
                 "reg-names": '"main", "dma"', "interrupts": irq,
                 "clocks": clocks, "clock-names": '"main", "dma"',
                 "clock-div": "<1>", "#address-cells": "<1>",
                 "#size-cells": "<0>", "status": '"disabled"'}
        if nd["name"] != name:
            fails.append(f"{label}: node {nd['name']!r} != {name!r}")
        for k, v in exact.items():
            if p.get(k) != v:
                fails.append(f"{label}: {k}={p.get(k)!r} != {v!r}")
        extra = sorted(set(p) - BUS_PROPS)
        if extra:
            fails.append(f"{label}: props nao-auditadas {extra} "
                         "(sem clock-frequency/resets/dmas/supply vendor)")
        kids = [n for n in bus_nodes if n["parent"] is nd]
        if kids:
            fails.append(f"{label}: filhos diretos na definicao "
                         f"{[k['name'] for k in kids]} (filho entra via "
                         "fragmento proprio auditado)")
    for label, (name, compat, reg) in WRAPS.items():
        nd = one(bus_nodes, label, "i2c-spi")
        if nd is None: continue
        p = nd["props"]
        if nd["name"] != name or p.get("compatible") != f'"{compat}", "syscon"' \
                or p.get("reg") != reg or p.get("#clock-cells") != "<1>" \
                or p.get("status") != '"disabled"' \
                or set(p) != {"compatible", "reg", "#clock-cells", "status"}:
            fails.append(f"{label}: wrap diverge do vendor: {p}")

    # Filhos de potencia: topologia exata, sem supply/IRQ/freq.
    for label, (bus, name, compat, reg) in CHILDREN.items():
        nd = one(chg_nodes, label, "charger-battery")
        if nd is None: continue
        p = nd["props"]
        if nd["parent"] is None or nd["parent"]["name"] != f"&{bus}":
            fails.append(f"{label}: pai != &{bus}")
        if nd["name"] != name or p.get("compatible") != f'"{compat}"' \
                or p.get("reg") != reg or p.get("status") != '"disabled"' \
                or set(p) != {"compatible", "reg", "status"}:
            fails.append(f"{label}: superficie diverge: {p}")
    for label, (parent, name, compat) in SUBCHILDREN.items():
        nd = one(chg_nodes, label, "charger-battery")
        if nd is None: continue
        p = nd["props"]
        if nd["parent"] is None or nd["parent"]["label"] != parent \
                or nd["name"] != name \
                or p.get("compatible") != f'"{compat}"' \
                or p.get("status") != '"disabled"' \
                or set(p) != {"compatible", "status"}:
            fails.append(f"{label}: superficie diverge: {p}")
    for nd in chg_nodes:
        if nd["name"].startswith("&") and nd["name"] not in ("&i2c5", "&i2c10"):
            fails.append(f"charger-battery: override inesperado {nd['name']}")
        if nd["name"].startswith("&") and nd["props"]:
            fails.append(f"charger-battery: override {nd['name']} com "
                         f"props {sorted(nd['props'])} (so filhos)")

    # Fronteira MT6363: SPMI-only, nunca I2C, nenhum supply fiado.
    for fname in ("mt6899-i2c-spi.dtsi", "mt6899-charger-battery.dtsi"):
        if '"mediatek,mt6363"' in frags[fname] or "&mt6363" in frags[fname]:
            fails.append(f"{fname}: MT6363 referenciado no lado I2C "
                         "(MT6363 e SPMI main-pmic@4, nao filho I2C)")
        for m in re.finditer(r"([\w-]+-supply)\s*=\s*<&(mt6363_\w+)>",
                             frags[fname]):
            fails.append(f"{fname}: {m.group(1)}=<&{m.group(2)}> fiado "
                         "sem lane de supply (rails so rotulados)")
    nd = one(pmic_nodes, "mt6363", "mt6363")
    if nd is not None:
        p = nd["props"]
        if nd["parent"] is None or nd["parent"]["name"] != "&spmi" \
                or nd["name"] != "main-pmic@4" \
                or p.get("compatible") != '"mediatek,mt6363"' \
                or p.get("reg") != "<0x4 0>" \
                or p.get("interrupt-parent") != "<&spmi>" \
                or p.get("interrupts") != "<4 0 4>" \
                or p.get("status") != '"disabled"':
            fails.append(f"mt6363: fronteira SPMI diverge: {p}")
    if frags["mt6899-mt6363.dtsi"].count('"mediatek,mt6363"') != 1:
        fails.append("mt6363: compatible mediatek,mt6363 != 1 ocorrencia")
    if re.search(r"&i2c\d+\s*\{", frags["mt6899-mt6363.dtsi"]):
        fails.append("mt6363: fragmento abre &i2cN (PMIC SPMI nao "
                     "pendura filho em barramento I2C)")

    # Placa: overrides redundantes disabled-only.
    for label in ("i2c0", "i2c5", "i2c6", "i2c10", "mt6363"):
        ovs = [n for n in board_nodes if n["name"] == f"&{label}"]
        if not ovs or any(n["props"] != {"status": '"disabled"'}
                          for n in ovs):
            fails.append(f"rodin.dts: &{label} override != "
                         "disabled-only redundante")

    print(f"buses={len(BUSES)}/4 wraps={len(WRAPS)}/4 "
          f"power-children={len(CHILDREN) + len(SUBCHILDREN)}/6 "
          "mt6363=spmi@4 supply-wired=0")
    for f in fails:
        print(f"FAIL: {f}")
    if fails:
        return 1
    print("verify OK: i2c0/5/6/10 superficie exata vendor disabled, "
          "sem freq/resets/dmas/supply inventados, MT6363 SPMI-only")
    return 0


if __name__ == "__main__":
    sys.exit(main())
