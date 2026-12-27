#!/usr/bin/env python3
"""Gate: binding mipi-tx x driver phy x DTS (clocks), fail-closed.

O probe do esqueleto faz devm_clk_get(dev, NULL) incondicional
(vendor clocks = <&clk26m>, sem nome). Logo o binding tem de
descrever clocks (maxItems 1), proibir clock-names, manter
status=disabled e NAO exigir clocks enquanto nao ha provider
clk26m na arvore (exigir quebraria o DTS atual). HW0.
Uso: [--binding F] [--driver F] [--dtsi F] (default: arvore repo).
Exit 0 PASS, 1 violacao, 2 ilegivel/fail-closed.
"""
import argparse, pathlib, re, sys
import yaml

ROOT = pathlib.Path(__file__).resolve().parents[1]
DEF = {
    "binding": ROOT / "Documentation/devicetree/bindings/phy/mediatek,mt6899-mipi-tx.yaml",
    "driver": ROOT / "drivers/phy/mediatek/phy-mtk-mipi-dphy-mt6899.c",
    "dtsi": ROOT / "arch/arm64/boot/dts/mediatek/mt6899-mipi-dphy.dtsi",
}

def main():
    ap = argparse.ArgumentParser()
    for k, v in DEF.items():
        ap.add_argument(f"--{k}", default=str(v))
    a = ap.parse_args()
    try:
        schema = yaml.safe_load(pathlib.Path(a.binding).read_text())
        driver = pathlib.Path(a.driver).read_text()
        dtsi = pathlib.Path(a.dtsi).read_text()
    except Exception as e:  # fail-closed
        print(f"FAIL ilegivel: {e}"); return 2
    errs = []
    if "devm_clk_get(dev, NULL)" not in driver:
        errs.append("driver sem lookup unnamed devm_clk_get(dev, NULL) "
                    "(contrato mudou: revisar binding junto)")
    props = schema.get("properties") or {}
    clocks = props.get("clocks")
    if not isinstance(clocks, dict) or clocks.get("maxItems") != 1:
        errs.append("binding sem clocks maxItems=1: no que o driver "
                    "consegue probe reprova em unevaluatedProperties")
    if props.get("clock-names") is not False:
        errs.append("clock-names nao proibido (lookup e unnamed)")
    if (props.get("status") or {}).get("const") != "disabled":
        errs.append("status != const disabled")
    if schema.get("unevaluatedProperties") is not False:
        errs.append("unevaluatedProperties != false")
    if "clocks" in (schema.get("required") or []):
        errs.append("clocks required sem provider clk26m na arvore "
                    "(quebra DTS atual; required so com o port)")
    nodes = re.findall(r"mipi-tx-config0@11e[0-9a-f]+\s*\{(.*?)\};", dtsi, re.S)
    if len(nodes) != 2:
        errs.append(f"esperadas 2 instancias mipi-tx, achei {len(nodes)}")
    for body in nodes:
        if 'status = "disabled"' not in body:
            errs.append("instancia mipi-tx sem status disabled")
        m = re.search(r"(?<!#)clocks\s*=\s*([^;]+);", body)
        if m and m.group(1).count("<&") != 1:
            errs.append("clocks da instancia != 1 entrada")
        if "clock-names" in body:
            errs.append("instancia com clock-names (lookup unnamed)")
    if errs:
        print("FAIL " + "; ".join(errs)); return 1
    print("PASS binding descreve clocks maxItems=1, clock-names proibido, "
          "status disabled, clocks opcional pre-clk26m, 2 instancias disabled")
    return 0

if __name__ == "__main__":
    sys.exit(main())
