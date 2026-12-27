#!/usr/bin/env python3
"""F5: binding pinctrl MT6899 == DT pio == header do driver. Fail-closed.

NAO-FLASHABLE, HW=0. Furo na base 895d88a: o binding aceitava qualquer
16 reg (endereco/tamanho livres), gpio-ranges de qualquer valor,
#address/#size-cells opcionais e status livre, e o exemplo usava reg
1-cell divergente do DT 2-cell -- mutacao em qualquer um dos tres
lados (binding/DT/driver) passava verde. Este checker amarra os tres:
  - binding: reg items oneOf de entradas const por celula
    [0,addr,0,0x1000] x16 na ordem (forma valida no meta-schema
    cell.yaml do dtschema; const de lista por entrada e invalido e
    o schema sozinho nao ordena o oneOf -- a ordem e pinada aqui
    contra DT e driver), reg-names const
    na ordem, status const disabled, required com #address/#size-cells
    e status, unevaluatedProperties false (mediatek,eint fora);
  - DT (mt6899.dtsi pio + pinmux/gpio-eint): reg/reg-names identicos,
    gpio-ranges <&pio 0 0 235>, #gpio/#interrupt-cells 2, status
    disabled em pio/pinmux/gpio filho, sem mediatek,eint e sem
    consumidor pinctrl-0 (fora de comentario) em mt6899*.dts*;
  - driver header: mt6899_pinctrl_bases[] nome/addr identicos,
    MT6899_NPINS 235, MT6899_NBASES 16;
  - binding EINT (mediatek,mt6983-eint.yaml, noite-0453/03):
    status const disabled + required (antes livre/ausente =
    enabled por omissao, sem driver p/ o sysirq), unevaluated
    false -- mesmo gate fail-closed do pio.
Exit 0=PASS, 1=FAIL, 2=uso/IO.
"""
import argparse, pathlib, re, sys

import yaml

BIND = "Documentation/devicetree/bindings/pinctrl/mediatek,mt6899-pinctrl.yaml"
EINT_BIND = "Documentation/devicetree/bindings/pinctrl/mediatek,mt6983-eint.yaml"
DTSI = "arch/arm64/boot/dts/mediatek/mt6899.dtsi"
PINMUX = "arch/arm64/boot/dts/mediatek/mt6899-pinmux.dtsi"
GPIOE = "arch/arm64/boot/dts/mediatek/mt6899-gpio-eint.dtsi"
HDR = "drivers/pinctrl/mediatek/pinctrl-mt6899.h"


def strip_comments(t):
    t = re.sub(r"/\*.*?\*/", "", t, flags=re.S)
    return re.sub(r"//[^\n]*", "", t)


def check_root(root):
    root = pathlib.Path(root)
    errs = []
    for rel in (BIND, EINT_BIND, DTSI, PINMUX, GPIOE, HDR):
        if not (root / rel).is_file():
            errs.append(f"ausente: {rel}")
    if errs:
        return errs
    doc = yaml.safe_load((root / BIND).read_text())
    props = doc.get("properties") or {}
    if doc.get("unevaluatedProperties") is not False:
        errs.append("binding: unevaluatedProperties != false")
    if (props.get("compatible") or {}).get("const") != "mediatek,mt6899-pinctrl":
        errs.append("binding: compatible const divergente")
    if (props.get("status") or {}).get("const") != "disabled":
        errs.append("binding: status nao e const disabled (fail-closed)")
    for k in ("#address-cells", "#size-cells"):
        if (props.get(k) or {}).get("const") != 2:
            errs.append(f"binding: {k} const != 2")
    req = set(doc.get("required") or [])
    for k in ("compatible", "reg", "reg-names", "gpio-controller",
              "#gpio-cells", "gpio-ranges", "interrupt-controller",
              "#interrupt-cells", "#address-cells", "#size-cells", "status"):
        if k not in req:
            errs.append(f"binding: required sem {k}")
    reg_items = ((props.get("reg") or {}).get("items") or {})
    oneof = reg_items.get("oneOf") if isinstance(reg_items, dict) else None
    bind_regs = []
    if isinstance(oneof, list):
        for entry in oneof:
            cells = (entry or {}).get("items") or []
            bind_regs.append([c.get("const") for c in cells
                              if isinstance(c, dict)])
    names_items = (props.get("reg-names") or {}).get("items") or []
    bind_names = [i.get("const") for i in names_items if isinstance(i, dict)]
    if len(bind_regs) != 16 or any(
            not (isinstance(r, list) and len(r) == 4 and r[0] == 0
                 and r[2] == 0 and r[3] == 0x1000) for r in bind_regs):
        errs.append(f"binding: reg items oneOf const != 16x [0,addr,0,0x1000]: {bind_regs}")
    if len(bind_names) != 16 or len(set(bind_names)) != 16:
        errs.append(f"binding: reg-names const != 16 unicos: {bind_names}")
    # exemplo tem que ser 2-cell como o DT (reg 1-cell era o furo)
    ex = "\n".join(doc.get("examples") or [])
    if "<0 0x10005000 0 0x1000>" not in ex or "#address-cells = <2>" not in ex:
        errs.append("binding: exemplo nao espelha reg 2-cell/#address-cells do DT")
    if "mediatek,eint" in props:
        errs.append("binding: mediatek,eint presente (EINT nao portado)")
    # EINT binding: mesmo gate fail-closed do pio. Sem status em
    # properties/required (furo noite-0453/03), o schema aceitava
    # status="okay" -- e ate ausencia de status, que o DT trata
    # como enabled -- num bloco sem driver que roteie o sysirq.
    edoc = yaml.safe_load((root / EINT_BIND).read_text())
    eprops = edoc.get("properties") or {}
    if edoc.get("unevaluatedProperties") is not False:
        errs.append("eint binding: unevaluatedProperties != false")
    if (eprops.get("status") or {}).get("const") != "disabled":
        errs.append("eint binding: status nao e const disabled (fail-closed)")
    if "status" not in set(edoc.get("required") or []):
        errs.append("eint binding: required sem status")

    dtsi = strip_comments((root / DTSI).read_text())
    m = re.search(r"pio:\s*pinctrl@10005000\s*\{(.*?)\n\t\t\};", dtsi, re.S)
    if not m:
        return errs + ["DT: no pio nao encontrado em mt6899.dtsi"]
    pio = m.group(1)
    dt_regs = [[int(a, 0), int(b, 0), int(c, 0), int(d, 0)] for a, b, c, d in
               re.findall(r"<(0x[0-9a-fA-F]+|\d+)\s+(0x[0-9a-fA-F]+|\d+)\s+"
                          r"(0x[0-9a-fA-F]+|\d+)\s+(0x[0-9a-fA-F]+|\d+)>",
                          pio.split("reg-names")[0])]
    if dt_regs != bind_regs:
        errs.append(f"DT reg != binding const:\n DT={dt_regs}\n bind={bind_regs}")
    nm = re.search(r'reg-names\s*=\s*([^;]+);', pio)
    dt_names = re.findall(r'"([^"]+)"', nm.group(1)) if nm else []
    if dt_names != bind_names:
        errs.append(f"DT reg-names != binding: {dt_names} vs {bind_names}")
    for pat, what in [(r'gpio-ranges\s*=\s*<&pio 0 0 235>;', "gpio-ranges <&pio 0 0 235>"),
                      (r'#gpio-cells\s*=\s*<2>;', "#gpio-cells 2"),
                      (r'#interrupt-cells\s*=\s*<2>;', "#interrupt-cells 2"),
                      (r'#address-cells\s*=\s*<2>;', "#address-cells 2"),
                      (r'#size-cells\s*=\s*<2>;', "#size-cells 2"),
                      (r'status\s*=\s*"disabled";', 'status disabled'),
                      (r'compatible\s*=\s*"mediatek,mt6899-pinctrl";', "compatible")]:
        if not re.search(pat, pio):
            errs.append(f"DT pio: falta {what}")
    if "mediatek,eint" in pio:
        errs.append("DT pio: mediatek,eint presente (EINT nao portado)")

    for rel in (PINMUX, GPIOE):
        t = strip_comments((root / rel).read_text())
        if 'status = "disabled"' not in t or 'status = "okay"' in t:
            errs.append(f"{rel}: status nao fail-closed disabled")
    dtsdir = root / "arch/arm64/boot/dts/mediatek"
    for p in sorted(dtsdir.glob("mt6899*.dts*")):
        t = strip_comments(p.read_text())
        if re.search(r"\bpinctrl-0\s*=", t):
            errs.append(f"{p.name}: consumidor pinctrl-0 (grupo inerte nao pode ser referenciado)")
        if re.search(r"\bmediatek,eint\s*=", t):
            errs.append(f"{p.name}: mediatek,eint= presente")

    hdr = (root / HDR).read_text()
    bases = [(n, int(a, 16)) for n, a in
             re.findall(r'\{\s*"([^"]+)",\s*(0x[0-9a-fA-F]+)\s*\}', hdr)]
    want = list(zip(bind_names, [r[1] for r in bind_regs])) if len(bind_regs) == 16 else []
    if bases != want:
        errs.append(f"driver bases != binding: {bases} vs {want}")
    for pat, what in [(r"#define\s+MT6899_NPINS\s+235\b", "MT6899_NPINS 235"),
                      (r"#define\s+MT6899_NBASES\s+16\b", "MT6899_NBASES 16")]:
        if not re.search(pat, hdr):
            errs.append(f"driver header: falta {what}")
    return errs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(pathlib.Path(__file__).resolve().parent.parent))
    a = ap.parse_args()
    try:
        errs = check_root(a.root)
    except (OSError, yaml.YAMLError) as e:
        print(f"FAIL io/yaml: {e}")
        return 2
    for e in errs:
        print(f"FAIL {e}")
    if errs:
        return 1
    print("PASS pinctrl+eint binding==DT==driver (16 reg/nomes, 235 pins, pio+eint disabled, sem eint/pinctrl-0)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
