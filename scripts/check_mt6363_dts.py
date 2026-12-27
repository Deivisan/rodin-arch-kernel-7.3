#!/usr/bin/env python3
"""Fail-closed checker lane 11: MT6363+MT6368 interrupts 3-cell.

NAO-FLASHABLE/HW=0. O fragmento lane-11 (7 rails upstream) NAO
substitui o mt6899-mt6363.dtsi da main (36 rails vendor, labels
duplicariam); integra-se a correcao de interrupts dele: SPMI
interrupt-controller #interrupt-cells=<3>, mt6363 <4 0 4> E
mt6368 <5 0 4> juntos -- um sem o outro = FAIL. Tudo disabled,
zero always-on/boot-on. Uso: check_mt6363_dts.py [raiz]
"""
import re
import sys
from pathlib import Path

ROOT = Path(sys.argv[1]) if len(sys.argv) > 1 else \
    Path(__file__).resolve().parent.parent
D = ROOT / "arch/arm64/boot/dts/mediatek"


def strip(t):
    return re.sub(r"/\*.*?\*/", "", t, flags=re.S)


def check(root_d=D):
    errs = []
    try:
        soc = strip((root_d / "mt6899.dtsi").read_text())
        frag = strip((root_d / "mt6899-mt6363.dtsi").read_text())
    except OSError as e:
        return [f"cannot read: {e}"]
    for name, body in (("mt6899.dtsi", soc), ("mt6363.dtsi", frag)):
        for bad in ("regulator-always-on", "regulator-boot-on", '"okay"'):
            # okay pode existir noutros nos do soc; so fragmento e estrito
            if bad in body and (name == "mt6363.dtsi" or bad != '"okay"'):
                errs.append(f"{name}: forbidden {bad}")
        if re.search(r"interrupts = <[45]>;", body):
            errs.append(f"{name}: 1-cell interrupts vendor malformed")
    spmi = re.search(r"spmi: spmi@1cc04000 \{(.*?)\n\t\t\tmt6685_mfd",
                     soc, flags=re.S)
    if not spmi or "interrupt-controller;" not in spmi.group(1) \
            or "#interrupt-cells = <3>;" not in spmi.group(1) \
            or 'status = "disabled";' not in spmi.group(1):
        errs.append("spmi: want interrupt-controller <3> + disabled")
    if not re.search(r"mt6368: second-pmic@5 \{.*?interrupt-parent = <&spmi>;\s*"
                     r"interrupts = <5 0 4>;", soc, flags=re.S):
        errs.append("mt6368: want interrupts=<5 0 4> under &spmi (junto)")
    if not re.search(r"&spmi \{\s*mt6363: main-pmic@4 \{.*?"
                     r"interrupt-parent = <&spmi>;\s*interrupts = <4 0 4>;",
                     frag, flags=re.S):
        errs.append("mt6363: want interrupts=<4 0 4> under &spmi")
    statuses = re.findall(r'status = "([^"]+)";', frag)
    if not statuses or any(s != "disabled" for s in statuses):
        errs.append(f"mt6363 fragment: statuses {statuses}, "
                    "want all disabled (main + regulators@30)")
    labels = re.findall(r"(mt6363_\w+): [\w-]+ \{", frag)
    if len(labels) != len(set(labels)) or len(labels) < 30:
        errs.append(f"mt6363 rails: {len(labels)} labels (main=36, sem regressao)")
    for rail in ("mt6363_vemc", "mt6363_vufs18", "mt6363_vio18"):
        if rail not in labels:
            errs.append(f"required rail missing: {rail}")
    return errs


if __name__ == "__main__":
    e = check()
    for x in e:
        print(f"FAIL: {x}")
    print("PASS mt6363+mt6368 interrupts 3-cell disabled" if not e
          else f"FAIL ({len(e)})")
    sys.exit(0 if not e else 1)
