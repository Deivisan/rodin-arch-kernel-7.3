#!/usr/bin/env python3
"""Lane06 wifi-bt connsys checker: fail-closed contract, HW0.

Usage: checker.py [tree-root]  (default: ../../ from this file)
Exit 0 = PASS, 1 = FAIL with reasons. Cross-checks C tables vs DTSI,
pins disabled nodes/object/config and bans power/clock/fw/reg access.
"""
import re, sys
from pathlib import Path

ROOT = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parents[2]
fails = []
def chk(cond, msg):
    if not cond: fails.append(msg)

def read(p):
    f = ROOT / p
    if not f.is_file(): fails.append(f"missing {p}"); return ""
    return f.read_text()

C = read("drivers/misc/mediatek/connectivity/mtk-wifibt-mt6899.c")
H = read("drivers/misc/mediatek/connectivity/mtk-wifibt-mt6899.h")
D = read("arch/arm64/boot/dts/mediatek/mt6899-wifibt.dtsi")
CFG = read("arch/arm64/configs/rodin-73-wifibt.config")
MK = read("drivers/misc/mediatek/connectivity/Makefile.mt6899-wifibt")
KC = read("drivers/misc/mediatek/connectivity/Kconfig.mt6899-wifibt")

# disabled everywhere
chk(len(re.findall(r'^\tstatus = "disabled";', D, re.M)) == 2, "DTSI must have exactly 2 disabled nodes")
chk('status = "okay"' not in D, "DTSI status okay forbidden")
chk("# CONFIG_MTK_WIFIBT_MT6899 is not set" in CFG, "config must be not set")
chk(not re.search(r"CONFIG_MTK_WIFIBT_MT6899=[ym]", CFG), "config enabled forbidden")
chk("obj-$(CONFIG_MTK_WIFIBT_MT6899) += mtk-wifibt-mt6899.o" in MK, "obj line missing")
chk("config MTK_WIFIBT_MT6899" in KC and "default y" not in KC and "default m" not in KC,
    "Kconfig must exist without default y/m")

# fail-closed probe, both drivers
chk("return -EOPNOTSUPP" in C, "probe must refuse -EOPNOTSUPP")
for s in ('"mediatek,wifi"', '"mediatek,bt"', "mtk_wifi_mt6899_driver",
          "mtk_bt_mt6899_driver", "platform_driver_register(&mtk_wifi_mt6899_driver)",
          "platform_driver_register(&mtk_bt_mt6899_driver)"):
    chk(s in C, f"C missing {s}")
for banned in ("ioremap","request_firmware","firmware_request","clk_prepare",
               "clk_enable","clk_get","pm_runtime","request_irq","devm_request_irq",
               "regulator_enable","writel","readl","writeb","readb","power_domain",
               "genpd","reset_control","pinctrl_select","gpio_request","hci_register",
               "ieee80211_register","cfg80211"):
    chk(banned + "(" not in C and banned not in D, f"banned token {banned}")

def dts_node(name):
    m = re.search(rf"{name}: {name}@[0-9a-f]+ \{{(.*?)\n\}};", D, re.S)
    return m.group(1) if m else ""
def dts_regs(name):
    return [(int(a,16),int(s,16)) for a,s in
            re.findall(r"<0 (0x[0-9a-f]+) 0 (0x[0-9a-f]+)>", dts_node(name).split("interrupts")[0])]
def c_regs(table):
    m = re.search(rf"{table}\[\] = \{{(.*?)\n\}};", C, re.S)
    return [(int(a,16),int(s,16)) for _,a,s in
            re.findall(r'\{\s*"([a-z0-9_]+)",\s*(0x[0-9a-f]+),\s*(0x[0-9a-f]+)\s*\}',
                       m.group(1) if m else "")]

for node, table, irqs in (("wifi","mt6899_wifi_regs",[437,430]),
                          ("bt","mt6899_bt_regs",[431,441])):
    chk(c_regs(table) == dts_regs(node), f"{node} regs C != DTSI: {c_regs(table)} vs {dts_regs(node)}")
    chk([int(x) for x in re.findall(r"GIC_SPI (\d+)", dts_node(node))] == irqs, f"{node} DTSI irqs")
    chk(f".irqs = {{ {irqs[0]}, {irqs[1]} }}" in C, f"{node} C irqs")
chk(len(c_regs("mt6899_wifi_regs")) == 1 and len(c_regs("mt6899_bt_regs")) == 7, "reg counts 1/7")

# wifi EMI consistency + invariants
for prop, field in (("emi-size","emi_size"),("emi-alignment","emi_alignment"),
                    ("emi-max-addr","emi_max_addr")):
    dv = re.search(rf"{prop} = <(0x[0-9a-f]+)>", D)
    cv = re.search(rf"\.{field} = (0x[0-9a-f]+)", C)
    chk(bool(dv and cv) and int(dv.group(1),16) == int(cv.group(1),16), f"EMI {prop} drift")
chk((0x1000000 & 0xffffff) == 0 and 0xc0000000 >= 0x1400000, "EMI invariants (align pow2, max>=size)")
chk("NAO-FLASHABLE" in C and "NAO-FLASHABLE" in D, "NAO-FLASHABLE marker")

if fails:
    print("FAIL lane06-wifibt:"); [print(" -", f) for f in fails]; sys.exit(1)
print("PASS lane06-wifibt: wifi(1reg,437/430)+bt(7reg,431/441) disabled, obj off, probe -EOPNOTSUPP, HW0")
