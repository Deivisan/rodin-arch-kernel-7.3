#!/usr/bin/env python3
"""Caca8-01: mediatek,mt6899-dsi binding x driver/DTS.

O probe esqueleto (mtk_dsi_mt6899.c) pede sem opcao
devm_clk_get("engine"/"digital"/"hs") e devm_phy_get("dphy");
o binding antigo so exigia compatible/reg/interrupts/status e
o exemplo nao tinha clocks/phys, entao um no sem clocks/phys
passava no schema e nunca probaria. Este teste trava:
required inclui clocks/clock-names/phys/phy-names/cells,
exemplo carrega essas props, nomes batem com o driver, e os
dois DTS existentes (rodin + ports-shape) ja satisfazem.
Uso: test_73_caca8_dsi_binding_required.py [ROOT]
Exit 0 PASS, 1 violacao. HW=0, NAO-FLASHABLE.
"""
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1]
BIND = ROOT / "Documentation/devicetree/bindings/display/mediatek,mt6899-dsi.yaml"
DRV = ROOT / "drivers/gpu/drm/mediatek/mtk_dsi_mt6899.c"
DTS = (
    "arch/arm64/boot/dts/mediatek/mt6899-rodin.dts",
    "arch/arm64/boot/dts/mediatek/mt6899-rodin-display-ports-shape.dts",
)
MUST_REQUIRE = {"compatible", "reg", "interrupts", "clocks",
                "clock-names", "phys", "phy-names",
                "#address-cells", "#size-cells", "status"}


def main():
    errs = []
    s = yaml.safe_load(BIND.read_text())
    missing = MUST_REQUIRE - set(s.get("required", []))
    if missing:
        errs.append(f"binding required sem {sorted(missing)}")
    props = s["properties"]
    if props["clocks"].get("minItems") != 3 or props["clocks"].get("maxItems") != 3:
        errs.append("clocks sem min/maxItems 3")
    if props["phys"].get("maxItems") != 1 or "minItems" in props["phys"]:
        errs.append("phys sem maxItems 1 (meta-schema rejeita minItems)")
    names = [i["const"] for i in props["clock-names"]["items"]]
    if names != ["engine", "digital", "hs"]:
        errs.append(f"clock-names {names} != engine/digital/hs")
    if props["phy-names"].get("const") != "dphy":
        errs.append("phy-names != dphy")
    ex = s["examples"][0]
    for needle in ("clocks =", 'clock-names = "engine", "digital", "hs";',
                   "phys =", 'phy-names = "dphy";',
                   'status = "disabled";'):
        if needle not in ex:
            errs.append(f"exemplo sem {needle!r}")
    # Nomes do binding = lookups obrigatorios do driver.
    if DRV.exists():
        c = DRV.read_text()
        for n in names:
            if f'devm_clk_get(dev, "{n}")' not in c:
                errs.append(f"driver sem devm_clk_get {n!r}")
        if 'devm_phy_get(dev, "dphy")' not in c:
            errs.append('driver sem devm_phy_get "dphy"')
        if "devm_clk_get_optional" in c or "devm_phy_optional_get" in c:
            errs.append("driver com lookup opcional (premissa caiu)")
    # DTS existentes ja cumprem o required novo (sem flip).
    for rel in DTS:
        p = ROOT / rel
        if not p.exists():
            continue
        t = re.sub(r"/\*.*?\*/", "", p.read_text(), flags=re.S)
        head = t.split("dsi@1420a000", 1)[1].split("panel", 1)[0]
        for needle in ("clocks =", "clock-names =", "phys =",
                       "phy-names =", "#address-cells = <1>;",
                       "#size-cells = <0>;", 'status = "disabled";'):
            if needle not in head:
                errs.append(f"{rel}: dsi sem {needle!r}")
    if errs:
        print("FAIL caca8-dsi-binding-required")
        for e in errs:
            print(" -", e)
        return 1
    print("PASS caca8-dsi-binding-required (clocks/phys required, HW=0)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
