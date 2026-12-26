#!/usr/bin/env python3
"""Checker fail-closed lane 46: bindings mt6368/mt6685 proprios.

NAO-FLASHABLE/HW=0, authorizes_flip sempre False. Valida:
- bindings separados por chip (sem enum combinado mt6363),
  #interrupt-cells const 3 nos dois (shape MFD upstream v12),
  mt6368 regulators{} sem reg/compatible/@ (base sem fonte:
  gate, nao copiar 0x30 do mt6363), always-on/boot-on e
  *-supply proibidos no schema dos rails;
- mt6685 sem regulators e sem interrupts proprios (nao
  inventar), RTC filho reservado/delegado;
- fragmento DTS: tudo disabled (7 nos), zero okay/always-on/
  boot-on/supply, 23 rails mt6368 verbatim, interrupts
  mt6368 <5 0 4>, spec RTC legado <0x9 0> exato (gate de
  traducao p/ 3 celulas, qualquer alongamento = invencao).
Uso: emenda...py <mt6899.dtsi> | check_mt6368_mt6685.py
"""
import re
import sys
from pathlib import Path

RAILS = ["vbuck1", "vbuck2", "vbuck3", "vbuck4", "vbuck5",
         "vbuck6", "vusb", "vaux18", "vrf13-aif", "vrf18-aif",
         "vant18", "vibr", "vio28", "vfp", "vtp", "vmch", "vmc",
         "vaud18", "vcn33-1", "vcn33-2", "vefuse",
         "vmch-eint-high", "vmch-eint-low"]
AUTHORIZES_FLIP = False
GATES = ["mt6368 regulators base/compatible sem fonte primaria",
         "mt6368 peripheral IRQ <5 0 4> nao verificado",
         "mt6685 RTC spec legado 2 celulas x dominio 3",
         "mt6685 RTC base=<0x580> x reg do draft upstream",
         "MFD mt6368/mt6685 upstream nao mergeado"]


def strip(t):
    return re.sub(r"/\*.*?\*/", "", t, flags=re.S)


def check_binding(chip, text):
    e = []
    if f"const: mediatek,{chip}" not in text:
        e.append(f"{chip}: compatible const ausente")
    for other in ("mt6363", "mt6368", "mt6685"):
        if other != chip and f"mediatek,{other}\n" in text:
            e.append(f"{chip}: enum combinado com {other}")
    if '"#interrupt-cells":\n    const: 3' not in text:
        e.append(f"{chip}: #interrupt-cells const 3 ausente")
    if "const: 2" in text:
        e.append(f"{chip}: cells=2 vendor presente")
    if "additionalProperties: false" not in text:
        e.append(f"{chip}: additionalProperties false ausente")
    if chip == "mt6368":
        for want in ("regulators:", "regulator-always-on: false",
                     "regulator-boot-on: false",
                     '"^.*-supply$": false',
                     "/schemas/regulator/regulator.yaml#"):
            if want not in text:
                e.append(f"mt6368 binding sem {want}")
        if re.search(r'^\s+"?regulators@', text, flags=re.M) or \
                "const: mediatek,mt6368-regulator" in text:
            e.append("mt6368: regulators@/compatible inventado "
                     "(base sem fonte primaria)")
    if chip == "mt6685":
        props = text.split("required:")[0]
        if re.search(r"^  regulators:", props, flags=re.M):
            e.append("mt6685: regulators inventado (vendor nao tem)")
        if re.search(r"^  interrupts:", props, flags=re.M):
            e.append("mt6685: interrupts proprio inventado")
        if "mt6685_rtc:" not in text:
            e.append("mt6685: no RTC filho nao reservado")
    return e


def check_dts(text):
    b = strip(text)
    e = []
    for bad in ('"okay"', "regulator-always-on", "regulator-boot-on",
                "-supply", "regulators@", "wakeup-source",
                "#interrupt-cells = <2>", "mediatek,mt6363",
                "#address-cells = <0>"):
        if bad in b:
            e.append(f"forbidden {bad}")
    if b.count('status = "disabled";') != 7:
        e.append("want 7 disabled (spmi,mt6685,rtc,fg x3,mt6368)")
    if b.count("#interrupt-cells = <3>;") != 3:
        e.append("want #interrupt-cells=<3> x3 (spmi,mt6685,mt6368)")
    for want in ('compatible = "mediatek,mt6368";',
                 'compatible = "mediatek,mt6685";',
                 'compatible = "mediatek,mt6685-rtc";',
                 "reg = <0x5 0>;", "reg = <0x9 0>;",
                 "interrupt-parent = <&spmi>;",
                 "interrupts = <5 0 4>;",
                 "interrupts = <0x9 0>;", "base = <0x580>;"):
        if want not in b:
            e.append(f"missing {want}")
    if re.search(r"interrupts = <0x9 0 \d+>;", b):
        e.append("RTC spec alongado p/ 3 celulas: invencao")
    seg = b.split("mt6685@9 {", 1)[-1].split("mt6685_rtc", 1)[0]
    if "interrupts =" in seg or "regulators" in seg:
        e.append("mt6685 com interrupts/regulators inventado")
    names = re.findall(r"mt6368_\w+: ([\w-]+) \{", b)
    if names != RAILS:
        e.append(f"rails {len(names)} != 23 ou ordem/nome drift")
    return e


def check_all(dts, b6368, b6685):
    return (check_dts(dts) + check_binding("mt6368", b6368)
            + check_binding("mt6685", b6685))


def main():
    here = (Path(__file__).parent.parent /
            "Documentation/devicetree/bindings/mfd")
    dts = sys.stdin.read()
    if not dts.strip():
        print("FAIL: fragmento vazio (stdin)")
        return 1
    errs = check_all(dts,
                     (here / "mediatek,mt6368.yaml").read_text(),
                     (here / "mediatek,mt6685.yaml").read_text())
    for x in errs:
        print(f"FAIL: {x}")
    if errs:
        print(f"FAIL ({len(errs)})")
        return 1
    print("PASS mt6368/mt6685 bindings proprios cells=3 disabled "
          "zero always-on/supply, authorizes_flip=False")
    for g in GATES:
        print(f"GATE: {g}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
