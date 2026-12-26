#!/usr/bin/env python3
"""Checker lane wifi-bt MT6899 7.3: C x DTS x Kconfig/config, fail-closed.
Uso: checker.py [tree]  -> PASS_OFFLINE (exit 0) ou FAIL (exit 1).
Nunca autoriza flash/HW: authorizes=False, hw=0 sempre."""
import re, sys
from pathlib import Path

FORBIDDEN = ["ioremap", "devm_ioremap", "clk_prepare", "clk_enable",
             "regulator_enable", "request_irq", "devm_request_irq",
             "request_firmware", "gpio_request", "power_domain",
             "cfg80211_register", "hci_register", "wmt", "flavor-bin"]

def check(tree: Path):
    errs = []
    drv = tree / "drivers/net/wireless/mediatek/mt6899-wifi-bt"
    try:
        c = (drv / "mtk-wifi-bt-mt6899.c").read_text()
        h = (drv / "mtk-wifi-bt-mt6899.h").read_text()
        kc = (drv / "Kconfig").read_text()
        mk = (drv / "Makefile").read_text()
        dts = (tree / "arch/arm64/boot/dts/mediatek/mt6899-wifi-bt.dtsi").read_text()
        cfg = (tree / "arch/arm64/configs/rodin-73-wifi-bt.config").read_text()
    except OSError as e:
        return [f"arquivo ausente: {e.filename}"]
    # fail-closed estrutural
    if dts.count('status = "disabled"') != 2 or '"okay"' in dts:
        errs.append("DTS: wifi+bt devem ser exatamente 2x disabled, sem okay")
    if "# CONFIG_MTK_WIFI_BT_MT6899 is not set" not in cfg or re.search(
            r"CONFIG_MTK_WIFI_BT_MT6899=[ym]", cfg):
        errs.append("config: MTK_WIFI_BT_MT6899 deve estar not set")
    if "default y" in kc or "default m" in kc:
        errs.append("Kconfig: sem default y/m")
    if "obj-$(CONFIG_MTK_WIFI_BT_MT6899)" not in mk:
        errs.append("Makefile: objeto nao gated pelo CONFIG")
    if c.count("return -EOPNOTSUPP;") != 1:
        errs.append("probe: exatamente um return -EOPNOTSUPP (recusa bind)")
    if re.search(r"return 0;\s*\n\}", c.split("probe")[-1]):
        errs.append("probe: return 0 proibido (bind liberado)")
    for tok in FORBIDDEN:
        # comentarios podem citar o que falta; codigo nao pode chamar
        code = re.sub(r"/\*.*?\*/", "", c, flags=re.S)
        code = re.sub(r"//.*", "", code)
        if tok in code:
            errs.append(f"codigo proibido nesta fase: {tok}")
    if "NAO-FLASHABLE" not in c or "NAO-FLASHABLE" not in dts:
        errs.append("marcador NAO-FLASHABLE ausente")
    # tabelas C x DTS
    def c_regs(arr):
        body = c.split(arr, 1)[1].split("};", 1)[0]
        return [(n, int(a, 16), int(s, 16)) for n, a, s in re.findall(
            r'\{\s*"([a-z0-9_]+)",\s*(0x[0-9a-f]+),\s*(0x[0-9a-f]+)\s*\}', body)]
    def dts_node(label):
        return dts.split(label, 1)[1].split("status", 1)[0]
    def dts_regs(label):
        return [(int(a, 16), int(s, 16)) for a, s in re.findall(
            r"<0 (0x[0-9a-f]+) 0 (0x[0-9a-f]+)>", dts_node(label))]
    def dts_irqs(label):
        return [int(x) for x in re.findall(r"GIC_SPI (\d+)", dts_node(label))]
    wifi, bt = c_regs("mt6899_wifi_regs"), c_regs("mt6899_bt_regs")
    if [(a, s) for _, a, s in wifi] != dts_regs("wifi: wifi@"):
        errs.append("wifi regs C != DTS")
    if [(a, s) for _, a, s in bt] != dts_regs("bt: bt@"):
        errs.append("bt regs C != DTS")
    if len(wifi) != 1 or len(bt) != 7:
        errs.append(f"contagem regs wifi={len(wifi)} bt={len(bt)} (esperado 1/7)")
    names = [n for n, _, _ in wifi + bt]
    if len(set(names)) != len(names):
        errs.append("nomes de reg duplicados")
    for kind, label in (("wifi", "wifi: wifi@"), ("bt", "bt: bt@")):
        m = re.search(rf'\.kind = "{kind}".*?\.irqs = \{{ (\d+), (\d+) \}}', c, re.S)
        if not m or [int(m.group(1)), int(m.group(2))] != dts_irqs(label):
            errs.append(f"{kind} IRQs C != DTS")
    all_irqs = dts_irqs("wifi: wifi@") + dts_irqs("bt: bt@")
    if len(set(all_irqs)) != 4 or 0 in all_irqs:
        errs.append("IRQs wifi+bt devem ser 4 SPIs distintos nao-zero")
    # EMI wifi C x DTS + invariantes; bt sem EMI
    for field, prop in (("emi_size", "emi-size"), ("emi_alignment", "emi-alignment"),
                        ("emi_max_addr", "emi-max-addr")):
        cm = re.search(rf"\.{field} = (0x[0-9a-f]+)", c)
        dm = re.search(rf"{prop} = <(0x[0-9a-f]+)>", dts)
        if not cm or not dm or int(cm.group(1), 16) != int(dm.group(1), 16):
            errs.append(f"EMI {field} C != DTS")
    emi = int(re.search(r"\.emi_size = (0x[0-9a-f]+)", c).group(1), 16)
    al = int(re.search(r"\.emi_alignment = (0x[0-9a-f]+)", c).group(1), 16)
    if al & (al - 1) or emi < al:  # vendor emi nao e multiplo do alignment
        errs.append("EMI alignment nao pot2 ou maior que emi_size")
    if c.count(".emi_size = 0,") != 1:
        errs.append("bt deve ter emi_size=0 (sem janela EMI propria)")
    # identidade/RF nao inventados
    for tok in ("bd_addr", "mac_addr", "ssid", "regdom", "country_code",
                "channels"):
        code_h = re.sub(r"/\*.*?\*/", "", c + h, flags=re.S)
        if tok in code_h:
            errs.append(f"identidade/RF inventado: {tok}")
    return errs

if __name__ == "__main__":
    tree = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent / "tree"
    errs = check(tree)
    if errs:
        print("FAIL " + "; ".join(errs)); sys.exit(1)
    print("PASS_OFFLINE wifi-bt fail-closed disabled authorizes=False hw=0 NAO-FLASHABLE")
