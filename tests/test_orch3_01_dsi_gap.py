#!/usr/bin/env python3
"""orch3-01 DSI host retry estreito: gap label/compatible DPHY 0121
vs consolidado cce2bc1, fail-closed zero escrita, negativos.
Leitura so: base + staging. Sem push/flash. python3 este arquivo."""
import pathlib, re, sys
BASE = pathlib.Path(__file__).resolve().parents[1]
LANE = pathlib.Path(__file__).resolve().parent
def rd(p): return (BASE/p).read_text()
p121 = rd("patches/rodin/0121-arm64-dts-mt6899-rodin-B7c-dsi0-completo-PROPOSTO.patch")
dtsi = rd("arch/arm64/boot/dts/mediatek/mt6899-mipi-dphy.dtsi")
rodin = rd("arch/arm64/boot/dts/mediatek/mt6899-rodin.dts")
dsi_c = rd("drivers/gpu/drm/mediatek/mtk_dsi_mt6899.c")
phy_c = rd("drivers/phy/mediatek/phy-mtk-mipi-dphy-mt6899.c")
cfg = rd("arch/arm64/configs/rodin-73-display-touch.config")
patch = (BASE/"docs/real/0001-dsi0-retarget-hs-dphy-mipi_tx_config0-PROPOSTO.patch").read_text()
FAIL=[]
def check(n,c):
    print(("PASS " if c else "FAIL ")+n)
    if not c: FAIL.append(n)

# --- gap existe na base (fato, nao desejo) ---
check("GAP label dsiphy0(0121) vs mipi_tx_config0(consolidado)",
      "dsiphy0: phy@11e90000" in p121 and "mipi_tx_config0:" in dtsi and "dsiphy0" not in dtsi)
check("GAP compatible mt6899-mipi-dphy(0121) vs mt6899-mipi-tx(consolidado+driver)",
      '"mediatek,mt6899-mipi-dphy"' in p121 and '"mediatek,mt6899-mipi-tx"' in dtsi
      and '"mediatek,mt6899-mipi-tx"' in phy_c and "mt6899-mipi-dphy" not in phy_c)
check("GAP 0121 sem sel-offset/clock-output-names/clk26m no no DPHY",
      "dispsys-sel-offset" not in p121 and "clock-output-names" not in p121)
check("consolidado tem sel-offset 170/174 + mipi_tx0_pll, clocks omitido de proposito",
      "dispsys-sel-offset = <0x170 0x174>" in dtsi and '"mipi_tx0_pll"' in dtsi
      and "clocks omitted on purpose" in dtsi
      and not any("<&clk26m>" in l and "*" not in l for l in dtsi.splitlines()))
check("duplicado se 0121 aplicar: mesmo reg 0x11e90000 nos dois",
      p121.count("0x11e90000")>=1 and "0x11e90000" in dtsi)
check("consolidado dsi0 disabled sem clocks/phys (0121 nao aplicado)",
      bool(re.search(r'dsi0: dsi@1420a000 \{[^}]*status = "disabled"', rodin, re.S)))

# --- validador do estado corrigido + negativos ---
GOOD = dict(ref="mipi_tx_config0", compat="mediatek,mt6899-mipi-tx",
            sel="<0x170 0x174>", out="mipi_tx0_pll", status="disabled",
            nodes_11e9=1, dsi=dsi_c, cfg=cfg, clk26m=False)
def validate(s):
    e=[]
    if s["ref"]!="mipi_tx_config0": e.append("ref")
    if s["compat"]!="mediatek,mt6899-mipi-tx": e.append("compat")
    if s["sel"]!="<0x170 0x174>": e.append("sel")
    if s["out"]!="mipi_tx0_pll": e.append("out")
    if s["status"]!="disabled": e.append("status")
    if s["nodes_11e9"]!=1: e.append("dup")
    if s["clk26m"]: e.append("clk26m-sem-provider")
    for bad in ("writel","ioremap","clk_prepare","clk_enable","phy_power_on(",
                "devm_clk_get_optional","devm_phy_optional_get","request_irq"):
        # phy_power_on( so como chamada; nome de fn do PHY nao entra aqui (dsi)
        if bad in s["dsi"]: e.append("escrita:"+bad)
    if "CONFIG_DRM_MEDIATEK_DSI_MT6899=y" in s["cfg"] or \
       "CONFIG_DRM_MEDIATEK_DSI_MT6899=m" in s["cfg"]: e.append("cfg-on")
    return e
check("corrigido valida limpo", validate(GOOD)==[])
NEG=[("ref dsiphy0",dict(ref="dsiphy0")),("compat mipi-dphy",dict(compat="mediatek,mt6899-mipi-dphy")),
 ("sem sel-offset",dict(sel="")),("sel errado",dict(sel="<0x170 0x178>")),
 ("sem clock-output",dict(out="")),("status okay",dict(status="okay")),
 ("no duplicado 11e9",dict(nodes_11e9=2)),("clk26m pendurado",dict(clk26m=True)),
 ("writel no DSI",dict(dsi=dsi_c+"\nwritel(1,x);")),
 ("clk_prepare no DSI",dict(dsi=dsi_c+"\nclk_prepare(c);")),
 ("clock opcional",dict(dsi=dsi_c.replace('devm_clk_get(dev, "hs")','devm_clk_get_optional(dev, "hs")'))),
 ("config =y",dict(cfg="CONFIG_DRM_MEDIATEK_DSI_MT6899=y"))]
for name,mut in NEG:
    s=dict(GOOD); s.update(mut)
    check(f"NEG rejeita: {name}", validate(s)!=[])

# --- patch staging fecha o gap sem habilitar nada ---
check("patch retarget hs+phys", patch.count("<&mipi_tx_config0>")==2 and "-"+chr(9)+chr(9)+"phys = <&dsiphy0>" in patch)
check("patch remove no dsiphy0", "-"+chr(9)+"dsiphy0: phy@11e90000" in patch)
check("patch sem status okay / sem clk26m / NAO-FLASHABLE",
      'status = "okay"' not in patch and "clocks = <&clk26m>" not in patch and "NAO-FLASHABLE" in patch)

# --- fail-closed zero escrita nos drivers reais ---
for bad in ("writel","writeb","writew","ioremap","clk_prepare","clk_enable",
            "clk_set_rate","regulator_","request_irq","pm_runtime"):
    check(f"DSI zero {bad}", bad not in dsi_c)
    check(f"PHY zero {bad}", bad not in phy_c)
check("DSI probe -ENODEV + clocks/phy nao-opcionais",
      "return -ENODEV;" in dsi_c and dsi_c.count("devm_clk_get(dev,")==3
      and 'devm_phy_get(dev, "dphy")' in dsi_c)
check("PHY probe -ENODEV, valida sel-offset, sem provider registrado",
      "return -ENODEV;" in phy_c and "dispsys-sel-offset" in phy_c
      and "devm_phy_create" not in phy_c and "clk_hw_register" not in phy_c)
check("config DSI not set", "# CONFIG_DRM_MEDIATEK_DSI_MT6899 is not set" in cfg)
print(f"\n{len(FAIL)} FAIL" if FAIL else "\nALL PASS")
sys.exit(1 if FAIL else 0)
