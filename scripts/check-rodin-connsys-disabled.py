#!/usr/bin/env python3
# Fail closed: MT6899 connsys (Wi-Fi/BT/GPS combo) on rodin, Linux 7.3.
#
# NAO-FLASHABLE, HW=0.  The combo nodes (consys/wifi/bt/connfem in
# mt6899-connsys.dtsi, re-pinned disabled in mt6899-rodin.dts) and the
# combo/wifi/bt config symbols must stay off until every provider the
# vendor path needs is ported and measured:
#   - scpsys CONN power domain (described in mt6899-scpsys.dtsi but the
#     controller is status = "disabled", no clocks/bus-prot yet),
#   - conn_infra clocks + resets, ANTSEL pinctrl states on connfem,
#   - a real EMI carveout (emi-addr is the vendor placeholder 0; no
#     memory-region/reserved-memory describes it),
#   - combo firmware (no firmware-name / WMT path in 7.3),
#   - a probe that does more than validate-and-refuse (-EOPNOTSUPP).
# Any flip (status != "disabled" on a node, a rodin.dts override or a
# connfem FEM child, or CONFIG_*=y/m for combo/wifi/bt) while any of
# those providers is absent is rejected here, so a one-line DTS or
# defconfig edit cannot half-power the combo.
#
# Always-on invariants (flip or not): exactly 25 consys reg windows in
# vendor order matching the driver-data table, no overlap/zero size;
# EMI layout sums (ro-bt+ro-gps+ro-wifi == ro, ro+rw+alignment ==
# emi-size, alignment power of two, ppb inside the carveout) and EMI
# DTS properties identical to the C driver-data table; wifi/bt GIC
# SPIs distinct; exactly the 6 FEM children, ids matching the C table
# (any extra/reordered connfem child is drift); bt 7 reg windows;
# Kconfig fragment has no default y/m and the Makefile fragment builds
# only under CONFIG_MTK_CONNSYS_MT6899.
#
# Lane19 hardening (each was a demonstrated bypass of the first gate):
# comments are stripped before any provider/status/banned-call scan,
# so a comment cannot fake a provider; EVERY rodin.dts override block
# for a label must pin status = "disabled" exactly once (a second
# &wifi { status = "okay"; }; or /delete-property/ status; after the
# pin is a flip, as is a duplicate status in the dtsi); provider
# wiring itself (power-domains/clocks/resets/memory-region/
# firmware-name/pinctrl-0, or a nonzero consys/wifi emi-addr) counts
# as a flip, so it may only land together with the full provider set;
# combo/wifi/bt symbols are scanned in every arch/arm64/configs file,
# not just three; banned-call scan covers the *_relaxed/_nowait/
# clk_prepare_enable/of_platform_populate variants and the header.
#
# Lane1812 hardening (each was a demonstrated bypass): the BT flip
# scan is the whole anchored family ^CONFIG_BT(_[A-Z0-9]+)*=[ym]$,
# not a hand list -- BT_MTK/BT_MTKSDIO/BT_MTKUART (the MT6899 combo
# transports), BT_BREDR/BT_6LOWPAN/BT_MSFTEXT/BT_AOSPEXT and any
# future BT_* enabled in any config file is a flip, while BTRFS_FS
# and BLK_WBT do not match.  Those seven are also pinned off
# explicitly in rodin_defconfig and seed-off.config.  A pinned-off
# line only counts anchored ^# CONFIG_<sym> is not set$ exactly:
# the same text inside a longer comment is not a pin.
#
# Caca7/06 hardening (demonstrated bypass): the flip scan only knew
# CFG80211/MAC80211/WLAN_VENDOR_MEDIATEK + the BT family, so flipping
# the foreign-Wi-Fi pins the connsys fragment itself carries
# (CONFIG_WLAN=y + CONFIG_MT7921E=m, which selects MAC80211/CFG80211
# in the resolved config), the MTK_WIFI_BT_MT6899 skeleton, or FM
# radio (MEDIA_RADIO_SUPPORT/RADIO_*) in every mirror passed PASS;
# and a listed symbol with a trailing comment (CONFIG_CFG80211=y # x)
# slipped the exact-line FLIP scan that BT_FLIP_RE already hardened.
# Now: anchored Wi-Fi/FM family scan (WIFI_FM_FLIP_RE) in every
# config file, spaces/trailing-comment count as enabled for every
# flip symbol, and WLAN/MTK_WIFI_BT_MT6899/MEDIA_RADIO_SUPPORT pins
# are required, not just absent.
#
# Reposicao-1655/08 bt-uart hardening (demonstrated bypass): bt reg
# VALUES were unchecked (count 7 only) and bt wiring beyond
# firmware-name (clocks/power-domains/pinctrl/dmas/*-gpios/
# wakeup-source/max-speed -- the BT_MTKUART transport arming set)
# passed this gate, as did a bluetooth child / max-speed / dmas on
# uart0-3 (mt6899.dtsi + rodin overrides).  Now bt regs are pinned
# to the 7 vendor windows and that wiring counts as a flip.
#
# Produtividade-1941/lane3 hardening (each was a demonstrated
# bypass, PASS rc=0 on both connsys+gps checkers): an invented GPS
# node outside the dtsi (&soc { gps@18810000 { status = "okay"; }; }
# in rodin.dts, a gnss@ sibling in the dtsi, or a gps@ node in
# mt6899.dtsi) was invisible -- GPS has no node/reg/IRQ of its own,
# it lives in the combo, so any gps/gnss node or compatible, any
# extra top-level dtsi node, a second consys-family node header in
# rodin/soc, a /delete-node/ of a pinned label, a duplicated EMI
# property (checker read the first, DTS merging keeps the last) or
# a swapped/duplicated compatible is invented hardware, rejected
# unconditionally.  The scpsys provider enabled alone (controller
# or any power-domain status != "disabled") is a partial-arming
# flip: it only passes together with the full provider set below.
# GNSS_*/RODIN_GPS_GATE/RODIN_GNSS/RODIN_CONNSYS_NMEA enabled in
# ANY config file is likewise a flip (the gps checker only scans
# its 3 mirrors; GNSS_UBX_SERIAL=m in another fragment, or the
# rodin gps skeletons =y in the connsys fragment, passed PASS).
#
# vigia-2003 lane7: o flip-scan era fail-open p/ contrabando, igual
# ao buraco ja fechado no checker BT (vigia-1913): so lia *.config
# + rodin_defconfig no nivel de cima de configs/ (extra sem sufixo,
# .config.bak e subdir nunca eram lidos) e os regex eram ancorados
# ^CONFIG_...=[ym]$ (espaco/tab inicial, export, aspas, =y;, =y#x e
# =Y/M passavam). Mutante provado PASS rc=0 na base a28ec94 com
# GNSS_UBX_SERIAL/WLAN em extra-sem-sufixo, BT_MTKUART em .bak,
# CFG80211 em subdir e 6 formas de contrabando no fragmento power.
# Agora: varredura recursiva qualquer sufixo (ilegivel = FAIL) e
# forma de contrabando reprova nas familias BT/Wi-Fi-FM/GPS-GNSS e
# nos FLIP_SYMBOLS, sem falso positivo em comentario (# CONFIG_..),
# BTRFS_FS/BLK_WBT/GNSSX/WLANX (simbolo diferente).
#
# drivers-offline-2246 lane3 (bluetooth): o no bt era denylist, nao
# allowlist -- resets/vdd-supply/mediatek,bt-flavor="dx3" no bt,
# reg-names drift/duplicado, prop extra ou filho hci@0 status="okay"
# dentro do override &bt passavam PASS rc=0 na base 2abcc0a (5/5
# mutantes), embora o binding mediatek,mt6899-bt.yaml ja rejeite via
# unevaluatedProperties:false.  Agora a forma exata do bt e pinada:
# props top-level exatamente [compatible, reg, reg-names,
# interrupts, status] nessa ordem, reg-names exatos, override &bt
# exatamente [status] sem filho; qualquer extra/duplicado/reordenado
# ou /delete-*/ reprova incondicionalmente (nao e flip negociavel).
#
# lote0371 hardening (demonstrated bypasses, PASS rc=0): consys/
# connfem/FEM nodes and the &consys/&wifi/&connfem overrides were
# denylist-only (only wifi/bt had exact shapes), so dmas/wakeup-
# source/*-supply on consys, a compatible swap + enabled child in
# &wifi, /delete-property/ + reg rewrite in &consys and consys
# reg-names drift all passed; devm_ioremap() slipped the banned
# scan (\b before ioremap), a Kconfig select MTK_COMBO and a
# Makefile lib-y line bypassed the config gate.  Now exact shapes
# for every node/override/FEM child, consys reg-names pinned to
# the C table, devm_ banned variants, Kconfig fragment declares
# only MTK_CONNSYS_MT6899 with no select/imply, and the Makefile
# fragment is exactly its one obj- line (comments aside).
#
# lote0387 hardening (demonstrated bypass, PASS rc=0): only
# rodin.dts/mt6899.dtsi/connsys.dtsi/scpsys.dtsi were read, so an
# &consys/&wifi { status = "okay"; }; appended to an included
# fragment (mt6899-pinmux.dtsi is included after the rodin pins,
# DTS merging keeps the last status) enabled the combo unseen;
# the same invisibility covered a gps node, a /delete-node/, a
# bt-uart bluetooth child on &uartN or a path reference
# &{/soc/consys@18000000} { ... }; in any included file.  Now the
# #include graph rooted at rodin.dts is followed (quoted and
# angle, unresolved/macro include = FAIL) and every reached file
# is scanned: connsys-family overrides only exist in rodin.dts,
# path references to the combo nodes exist nowhere.
#
# Usage: check-rodin-connsys-disabled.py [tree-root]
#   tree-root defaults to the parent of this script's directory.
# Exit 0 = PASS (fail-closed state intact), 1 = FAIL with reasons.
import pathlib
import re
import sys

DTSI = "arch/arm64/boot/dts/mediatek/mt6899-connsys.dtsi"
RODIN = "arch/arm64/boot/dts/mediatek/mt6899-rodin.dts"
SOC_DTSI = "arch/arm64/boot/dts/mediatek/mt6899.dtsi"
SCPSYS = "arch/arm64/boot/dts/mediatek/mt6899-scpsys.dtsi"
DRIVER_C = "drivers/misc/mediatek/connectivity/mtk-connsys-mt6899.c"
DRIVER_H = "drivers/misc/mediatek/connectivity/mtk-connsys-mt6899.h"
KCONFIG_FRAG = ("drivers/misc/mediatek/connectivity/"
                "Kconfig.mt6899-connsys")
MAKEFILE_FRAG = ("drivers/misc/mediatek/connectivity/"
                 "Makefile.mt6899-connsys")
CONFIGS_DIR = "arch/arm64/configs"
DEFCONFIG = "arch/arm64/configs/rodin_defconfig"
SEED_OFF = "arch/arm64/configs/seed-off.config"
FRAG_COMBO = "arch/arm64/configs/rodin-73-connsys.config"
FRAG_DRIVER = "arch/arm64/configs/rodin-73-connsys-driver.config"

# label -> node header in the dtsi
NODES = {
    "consys": "consys: consys@18000000 {",
    "wifi": "wifi: wifi@18000000 {",
    "bt": "bt: bt@18800000 {",
    "connfem": "connfem: connfem {",
}
# config symbol -> file that must pin it explicitly off
PINNED_OFF = [
    ("MTK_COMBO", FRAG_COMBO),
    ("MTK_COMBO_CHIP_CONSYS_6899", FRAG_COMBO),
    ("CFG80211", FRAG_COMBO),
    ("MAC80211", FRAG_COMBO),
    ("BT", FRAG_COMBO),
    ("MTK_CONNSYS_MT6899", FRAG_DRIVER),
    ("BT", DEFCONFIG),
    ("CFG80211", DEFCONFIG),
    ("MAC80211", DEFCONFIG),
    ("WLAN_VENDOR_MEDIATEK", DEFCONFIG),
    # lane1761: mini-build so usa rodin_defconfig (fragmentos nao sao
    # mesclados); pin do combo tem que existir nele tambem.
    ("MTK_COMBO", DEFCONFIG),
    ("MTK_COMBO_CHIP_CONSYS_6899", DEFCONFIG),
    ("MTK_CONNSYS_MT6899", DEFCONFIG),
    # GNSS serial estrangeiro ao connsys (lane1927/1909): GPS do
    # MT6899 vive no combo; drivers/gnss nao tem provider no rodin.
    ("GNSS", FRAG_COMBO),
    ("GNSS_MTK_SERIAL", FRAG_COMBO),
    ("GNSS", DEFCONFIG),
    ("GNSS_MTK_SERIAL", DEFCONFIG),
    # caca7/06: skeleton wifi-bt e FM pinados no defconfig que o
    # mini-build compila; WLAN pinado no fragmento connsys.
    ("MTK_WIFI_BT_MT6899", DEFCONFIG),
    ("MEDIA_RADIO_SUPPORT", DEFCONFIG),
    ("WLAN", FRAG_COMBO),
]
# BT family members that must be pinned off explicitly in both the
# defconfig and its seed-off mirror: the MediaTek combo transports
# plus the core features a BT=y flip would drag in.  Enablement of
# any BT_* anywhere is already a flip (BT_FLIP_RE below); these pins
# make the off state deliberate and greppable, not just absent.
BT_PINNED_OFF = ["BT_BREDR", "BT_6LOWPAN", "BT_MSFTEXT", "BT_AOSPEXT",
                 "BT_MTK", "BT_MTKSDIO", "BT_MTKUART"]
PINNED_OFF += [(sym, rel) for rel in (DEFCONFIG, SEED_OFF)
               for sym in BT_PINNED_OFF]
# Non-BT symbols whose enablement counts as a flip wherever they
# appear.  BT itself and every BT_* are covered by BT_FLIP_RE: a
# hand list silently misses the next transport/feature symbol.
FLIP_SYMBOLS = [
    "MTK_COMBO", "MTK_COMBO_CHIP_CONSYS_6899", "MTK_CONNSYS_MT6899",
    "CFG80211", "MAC80211", "WLAN_VENDOR_MEDIATEK",
    "CFG80211", "MAC80211", "BT", "WLAN_VENDOR_MEDIATEK",
    "BT_HCIBTUSB_MTK", "BT_HCIUART", "BT_HCIBTUSB", "BT_HCIBTSDIO",
    "GNSS", "GNSS_MTK_SERIAL",
]
# Anchored whole-line: CONFIG_BT=y, CONFIG_BT_MTK=m, ...  The
# (_[A-Z0-9]+)* tail is what keeps CONFIG_BTRFS_FS=m and
# CONFIG_BLK_WBT=y from matching.  A trailing comment still counts
# as enabled (fail closed), spaces around '=' too.
BT_FLIP_RE = re.compile(
    r"^\s*(?:export\s+)?CONFIG_(BT(?:_[A-Z0-9]+)*)"
    r"\s*=\s*[\"']?[ymYM].*$", re.M)
# Wi-Fi/FM family, same anchored shape as BT_FLIP_RE: WLAN core and
# every WLAN_VENDOR_*, the MediaTek mt76/mt79 drivers (MT76x0U has
# mixed case; PINCTRL_MT7622/COMMON_CLK_MT7981 do not match, they do
# not start with MT7), the MT6899 wifi-bt skeleton, the foreign
# Wi-Fi drivers the connsys fragment pins off, MAC80211_HWSIM and
# FM radio (MEDIA_RADIO_SUPPORT/RADIO_*).  Enabling any of them in
# any config file is a flip: none has a provider/firmware on rodin,
# and several select CFG80211/MAC80211 past the literal pins.
# reposicao-1612: RODIN_CONNSYS_WIFI_BT (2o esqueleto wifi-bt,
# drivers/net/wireless/mediatek/rodin/rodin_connsys_wifi_bt.c) nao
# estava em nenhum flip-scan; =y/m em fragmento passava PASS.
WIFI_FM_FLIP_RE = re.compile(
    r"^\s*(?:export\s+)?CONFIG_(WLAN(?:_[A-Z0-9]+)*|MT7[69][A-Za-z0-9_]*"
    r"|MTK_WIFI_BT_MT6899|RODIN_CONNSYS_WIFI_BT|IWLWIFI|MWIFIEX|ATH[0-9]+K[A-Za-z0-9_]*"
    r"|ATH6KL|CARL9170|WIL6210|B43(?:LEGACY)?|BRCM[FS]MAC"
    r"|RTW8[89][A-Za-z0-9_]*|RTL8[A-Za-z0-9_]*|LIBERTAS[A-Za-z0-9_]*"
    r"|RT2X00[A-Za-z0-9_]*|RT2800(?:USB|PCI)"
    r"|RT(?:73|2500|61|2400)[A-Za-z0-9_]*|WL(?:1251|12XX|18XX)"
    r"|CW1200|RSI_91X|ZD1211RW|ADM8211|AT76C50X_USB"
    r"|HOSTAP[A-Za-z0-9_]*|ORINOCO[A-Za-z0-9_]*|MAC80211_HWSIM"
    r"|MEDIA_RADIO_SUPPORT|RADIO(?:_[A-Z0-9]+)+)"
    r"\s*=\s*[\"']?[ymYM].*$", re.M)
# GPS/GNSS family, same anchored shape: GNSS core + every GNSS_*
# serial/USB driver (foreign to the combo, no node/provider), plus
# the rodin gps skeletons (gate/gnss/nmea parser).  GNSSX is a
# different symbol and does not match.
GPS_FLIP_RE = re.compile(
    r"^\s*(?:export\s+)?CONFIG_(GNSS(?:_[A-Z0-9]+)*|RODIN_GPS_GATE"
    r"|RODIN_GNSS|RODIN_CONNSYS_NMEA)\s*=\s*[\"']?[ymYM].*$", re.M)
# Invented GPS hardware: GPS lives inside the combo (only the
# ro-gps EMI slice is gps-specific), so a gps/gnss node header or
# compatible anywhere in dtsi/rodin/soc is invented, not a flip
# that providers could legitimise.  Comments are already stripped.
GPS_NODE_RE = re.compile(
    r"(?<![\w&/-])(?:gps|gnss)(?:@[\w]+)?\s*\{"
    r"|compatible\s*=\s*\"[^\"]*(?:gps|gnss)[^\"]*\"")
# A second consys-family node header in rodin.dts/mt6899.dtsi (the
# real ones live in the dtsi; rodin only re-pins via &label) is a
# duplicate/invented combo description.
FAMILY_NODE_RE = re.compile(
    r"(?<![\w&-])(?:consys|connsys|connfem|wifi|bt)"
    r"(?:@[\w]+)?\s*\{")
DELETE_NODE_RE = re.compile(
    r"/delete-node/\s*&(?:consys|wifi|bt|connfem|gps|gnss)"
    r"(?![\w-])")
# Exact compatibles: a swapped/duplicated compatible rebinds the
# disabled node to a foreign driver the day status flips.
COMPATIBLES = {"consys": "mediatek,mt6899-consys",
               "wifi": "mediatek,wifi", "bt": "mediatek,bt",
               "connfem": "mediatek,connfem"}
# Exact bt shape (lane3): allowlist, not denylist.  Mirrors the
# disabled-only binding mediatek,mt6899-bt.yaml (compatible const,
# 7 reg/reg-names, 2 interrupts, status const disabled,
# unevaluatedProperties: false) and the reg-names golden already
# pinned by check-rodin-wifi-bt.py.
BT_PROPS = ["compatible", "reg", "reg-names", "interrupts", "status"]
BT_REG_NAMES = ["bgfsys", "conn_infra_rgu", "conn_infra_cfg",
                "sys_ram", "conn_host_csr_top", "bgfsys_hw_info",
                "coninfra_cfg_ao"]
# Antenna/coex/SAR properties (lane wifi-antenna): ANTSEL pin set is
# unresolved, epa-elna is #if 0 on rodin and no SAR/TX-power table was
# measured (HW=0), so any such property on consys/wifi/bt/connfem, a
# FEM child or a rodin override is invented RF data / provider wiring
# and counts as a flip. The bindings already reject these names
# structurally (unevaluated/additionalProperties: false); naming them
# here keeps the CI gate from passing a DTS dtbs-check would reject.
ANTENNA_COEX_SAR_RE = re.compile(
    r"(?i)(?<![\w-])(?:[\w]+,)?(?:antenna|antsel|ant-sel|coex|sar"
    r"|tx-power|tx_power|epa-elna|elna)[\w,-]*\s*=")
# Provider/firmware wiring in a rodin.dts override or a connfem FEM
# child is the same piecemeal flip as wiring in the dtsi node itself:
# DTS merging applies it even while status stays "disabled", and a
# later status flip would inherit it unaudited.  The override scan
# below previously covered only antenna/coex/SAR + pinctrl, so
# &consys { status = "disabled"; firmware-name = "...";
# power-domains = <&scpsys 1>; }; passed PASS (mutant b05).
# c05: wakeup-source is a boolean property (no "="), *-supply/phys
# are providers too, and plain gpios/pinctrl-names arm the node
# without any *-gpios/pinctrl-N; emi-addr zero spelled 0x0/<0 0>
# is still the placeholder, not wiring.
PROVIDER_WIRING_RE = re.compile(
    r"(?<![\w-])(?:firmware-name|power-domains|power-domain-names"
    r"|clocks|clock-names|assigned-clocks|assigned-clock-rates"
    r"|assigned-clock-parents|resets|reset-names|memory-region"
    r"|dmas|dma-names|iommus|mboxes|max-speed|current-speed"
    r"|gpios|[\w]+-gpios|[\w]+-supply|phys|phy-names"
    r"|pinctrl-names|pinctrl-[0-9]+)\s*="
    r"|(?<![\w-])wakeup-source\s*(?:=|;)"
    r"|(?<![\w-])emi-addr\s*=\s*<"
    r"(?!\s*(?:0[xX]0+|0+)(?:\s+(?:0[xX]0+|0+))?\s*>)[^>]*>")
CONFIG_FILES = [DEFCONFIG, SEED_OFF, FRAG_COMBO, FRAG_DRIVER]
DTS_DIR = "arch/arm64/boot/dts/mediatek"
# lote0409: cpp aceita espaco/comentario entre '#' e 'include'
# (strip_comments ja vira '/*x*/' em espaco), entao '# include
# "evil.dtsi"' com &wifi okay no fragmento passava PASS rc=0 sem
# entrar no grafo. include_next/import sao o mesmo contrabando.
INCLUDE_RE = re.compile(
    r'(?m)^[ \t]*(?:#[ \t]*(?:include_next|include|import)'
    r'|/include/)[ \t]*'
    r'(?:"([^"]+)"|<([^>]+)>)')
# Path reference override: &{/soc/consys@18000000} { status = ...; };
# rebinds the node without its label, so the &label scans miss it.
PATH_REF_RE = re.compile(
    r"&\{[^}]*?(?:consys|connsys|connfem|wifi|bt)"
    r"(?:@[\w]+)?[^}]*?\}\s*\{"
    r"|/delete-node/\s*&\{[^}]*?"
    r"(?:consys|connsys|connfem|wifi|bt)[^}]*?\}")
UART_BAD_RE = re.compile(
    r"bluetooth\s*\{|max-speed\s*=|current-speed\s*="
    r"|wakeup-source\b|[\w-]+-gpios\s*=|dmas\s*=")
# Prefix patterns: clk_prepare_enable(), writel_relaxed(),
# request_firmware_nowait(), ioremap_wc() etc. must not slip past a
# scan for the plain names.  of_platform_populate() would instantiate
# the wifi/connfem children the skeleton must leave alone.
BANNED_CALLS = [r"ioremap\w*", r"platform_ioremap\w*",
                r"request_firmware\w*",
                r"clk_prepare\w*", r"clk_enable\w*", r"clk_get\w*",
                r"pm_runtime\w*", r"request_irq\w*",
                r"regulator_(?:enable|get)\w*", r"writel\w*",
                r"readl\w*", r"write[bwq]\w*", r"read[bwq]\w*",
                r"__raw_(?:write|read)\w*", r"memcpy_(?:to|from)io",
                r"dma_alloc\w*", r"gpiod_get\w*",
                r"reset_control_get\w*", r"of_iomap",
                r"of_platform_(?:default_)?populate"]
# DTS property -> C EMI field, for the DTS<->driver-data cross-check.
EMI_FIELDS = [("emi-size", "emi_size"), ("ro-bt-emi-size", "ro_bt_size"),
              ("ro-gps-emi-size", "ro_gps_size"),
              ("ro-wifi-emi-size", "ro_wifi_size"),
              ("ro-emi-size", "ro_size"), ("rw-emi-size", "rw_size"),
              ("emi-alignment", "alignment"),
              ("emi-max-addr", "max_addr"),
              ("ppb-emi-offset", "ppb_offset")]


def read(root, rel, errors):
    p = root / rel
    if not p.is_file():
        errors.append(f"missing file: {rel}")
        return ""
    return p.read_text()


def node_block(text, header):
    """Body of `header ... };` with brace counting (children nest)."""
    i = text.find(header)
    if i < 0:
        return None
    j = text.find("{", i)
    depth = 0
    for k in range(j, len(text)):
        if text[k] == "{":
            depth += 1
        elif text[k] == "}":
            depth -= 1
            if depth == 0:
                return text[j + 1:k]
    return None


def strip_comments(text):
    """Drop /* */ and // comments: they must not fake a provider,
    a status pin, or hide a banned call.  String-aware (lote0437):
    the regex version treated "/*" inside a string literal as a
    comment opener, so s = "/*"; &wifi { status = "okay"; };
    s = "*/"; hid the flip from every scan while dtc applied it
    (strings are not comments).  Strings are copied verbatim, so
    firmware-name = "mt6899/connsys.bin" survives too.
    """
    out, i, n = [], 0, len(text)
    while i < n:
        if text[i] == '"':
            j = i + 1
            while j < n and text[j] != '"':
                j += 2 if text[j] == "\\" else 1
            out.append(text[i:j + 1])
            i = j + 1
        elif text.startswith("/*", i):
            j = text.find("*/", i + 2)
            if j < 0:  # unterminated comment: drop the rest
                break
            out.append(" ")
            i = j + 2
        elif text.startswith("//", i):
            j = text.find("\n", i)
            i = n if j < 0 else j
        else:
            out.append(text[i])
            i += 1
    return "".join(out)


def top_statuses(block):
    """Every status of the node itself, in source order.

    lote0270: the old scan was line-anchored (re.match per line),
    so a second status on the SAME line -- status = "disabled";
    status = "okay"; on consys, where dtc keeps the last value --
    and a /delete-property/ status; in an override (absent status
    means available) both passed PASS rc=0 despite the header
    claiming the delete was a flip.  Scan the whole top level
    (children removed by top_level) for every assignment, in any
    position, plus the delete as a "<deleted>" entry, so callers
    comparing == ["disabled"] reject both.  A status-looking
    string inside another property value also matches: fail
    closed, no pinned node carries one.
    """
    out = []
    for m in re.finditer(
            r'(?<![\w-])status\s*=\s*"([^"]+)"\s*;'
            r'|/delete-property/\s+status\s*;',
            top_level(block)):
        out.append(m.group(1) if m.group(1) is not None
                   else "<deleted>")
    return out


def top_level(block):
    """Block text with nested child nodes removed, so a property on
    wifi/connfem cannot pose as a consys provider (or vice versa)."""
    out, depth = [], 0
    for ch in block:
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
        elif depth == 0:
            out.append(ch)
    return "".join(out)


def top_props(block):
    """Ordered top-level property names of a node body.

    Boolean props (no "="), /delete-property/ and /delete-node/
    statements and child-node headers all count as entries, so an
    exact-list comparison against an allowlist rejects extras,
    duplicates and reorderings alike.  A ";" inside a string value
    would split into a bogus entry and fail closed; no pinned bt
    value contains one.
    """
    props = []
    for stmt in top_level(block).split(";"):
        stmt = stmt.strip()
        if not stmt:
            continue
        name = stmt.split("=", 1)[0].strip()
        if name.startswith("/delete"):
            name = " ".join(name.split()[:2])
        props.append(name)
    return props


def exact_props(block):
    """top_props, but child-node headers are dropped instead of
    merging into the previous statement (consys/connfem bodies).
    Children themselves are checked separately via
    direct_children; this is only the node's own prop list."""
    props, seg, depth = [], [], 0
    for ch in block:
        if ch == "{":
            if depth == 0:
                seg = []
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                seg = []
        elif depth == 0:
            if ch == ";":
                stmt = "".join(seg).strip()
                seg = []
                if stmt:
                    name = stmt.split("=", 1)[0].strip()
                    if name.startswith("/delete"):
                        name = " ".join(name.split()[:2])
                    props.append(name)
            else:
                seg.append(ch)
    return props


def direct_children(block):
    """[(name, body)] of the child nodes directly under block."""
    children, depth, boundary, i = [], 0, 0, 0
    while i < len(block):
        ch = block[i]
        if ch == "{":
            if depth == 0:
                header = block[boundary:i].strip()
                name = header.rsplit(":", 1)[-1].strip()
                name = name.split("@", 1)[0].strip()
                body = node_block(block[boundary:], header + " {")
                children.append((name, body if body is not None else ""))
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                boundary = i + 1
        elif ch == ";" and depth == 0:
            boundary = i + 1
        i += 1
    return children


def override_blocks(text, label):
    """Bodies of every &label { ... }; block, in file order.  DTS
    merging makes the last one win, so checking only the first pin
    is a bypass."""
    out = []
    for m in re.finditer(rf"&{label}(?![\w-])\s*\{{", text):
        depth = 0
        for k in range(m.end() - 1, len(text)):
            if text[k] == "{":
                depth += 1
            elif text[k] == "}":
                depth -= 1
                if depth == 0:
                    out.append(text[m.end():k])
                    break
    return out


def dts_include_graph(root, errors):
    """{path: stripped text} of every file rodin.dts pulls in.

    DTS merging applies an override from any included fragment
    exactly like one in rodin.dts itself, so scanning only the
    four named files left every other fragment (pinmux is
    included after the disabled pins) as a smuggling route.
    Unresolved or macro includes fail closed: a file this gate
    cannot read is a file it cannot vouch for.
    """
    seen, stack = {}, [root / RODIN]
    while stack:
        path = stack.pop()
        key = path.resolve() if path.exists() else path.absolute()
        if key in seen:
            continue
        try:
            text = strip_comments(path.read_text())
        except OSError as e:
            errors.append(f"dts include ilegivel: {path} ({e})")
            continue
        seen[key] = text
        for line in text.splitlines():
            if re.match(r"[ \t]*(?:#[ \t]*(?:include_next|include|import)|/include/)\b", line) \
                    and not INCLUDE_RE.match(line):
                errors.append(f"{path}: include nao literal "
                              f"{line.strip()!r} (fail closed)")
        for quoted, angled in INCLUDE_RE.findall(text):
            inc = quoted or angled
            hit = next((c for c in (path.parent / inc,
                                    root / DTS_DIR / inc,
                                    root / "arch/arm64/boot/dts" / inc,
                                    root / "include" / inc,
                                    root / inc) if c.is_file()), None)
            if hit is None:
                errors.append(f"{path}: include nao resolvido "
                              f"{inc!r} (fail closed)")
            else:
                stack.append(hit)
    return seen


def regs_of(block):
    return [(int(a, 16), int(s, 16)) for a, s in
            re.findall(r"<0 (0x[0-9a-fA-F]+) 0 (0x[0-9a-fA-F]+)>", block)]


def u32(block, prop):
    m = re.search(rf"(?<![\w-]){re.escape(prop)}\s*=\s*<(0x[0-9a-fA-F]+|\d+)>",
                  block)
    return int(m.group(1), 0) if m else None


def probe_body(c_src):
    m = re.search(r"_probe\(struct platform_device \*\w+\)\s*\{", c_src)
    if not m:
        return None
    depth = 0
    for i in range(m.end() - 1, len(c_src)):
        if c_src[i] == "{":
            depth += 1
        elif c_src[i] == "}":
            depth -= 1
            if depth == 0:
                return c_src[m.end() - 1:i + 1]
    return None


def probe_returns_ok(c_src, allow_ret=True):
    # noite-1109-c3 lane09: presenca de "return -EOPNOTSUPP" nao
    # basta -- early "return 0;" ou "ret = 0; return ret;" antes
    # dele ligava o bind com a recusa inalcancavel. Todo return do
    # probe tem que ser -E* (ou o "return ret;" guardado por
    # "if (ret)" do validate_dt) e o ultimo -EOPNOTSUPP. O helper
    # validate_dt tem return 0 legitimo fora do probe: por isso o
    # escopo e o corpo do probe, nao o arquivo (cf. modem-ccci).
    body = probe_body(c_src)
    if body is None:
        return False
    rets = [r.strip() for r in re.findall(r"return\s+([^;]+);", body)]
    guarded = len(re.findall(r"if\s*\(\s*ret\s*\)\s*return\s+ret\s*;",
                             body))
    if rets.count("ret") != (guarded if allow_ret else 0):
        return False
    return bool(rets) and rets[-1] == "-EOPNOTSUPP" and all(
        re.fullmatch(r"-E[A-Z]+", r) or r == "ret" for r in rets)


def check(root):
    errors = []
    dtsi = strip_comments(read(root, DTSI, errors))
    rodin = strip_comments(read(root, RODIN, errors))
    soc_dtsi = strip_comments(read(root, SOC_DTSI, errors))
    scpsys = strip_comments(read(root, SCPSYS, errors))
    c_src = strip_comments(read(root, DRIVER_C, errors))
    h_src = strip_comments(read(root, DRIVER_H, errors))
    kconfig = read(root, KCONFIG_FRAG, errors)
    makefile = read(root, MAKEFILE_FRAG, errors)
    configs = {rel: read(root, rel, errors) for rel in CONFIG_FILES}
    if errors:
        return errors
    # A combo/wifi/bt symbol enabled in ANY config fragment (e.g.
    # rodin-73-power-failclosed.config, seed-off.config) is a flip,
    # not only in the three files that pin symbols off.
    cfg_dir = root / CONFIGS_DIR
    if cfg_dir.is_dir():
        # Recursivo, qualquer sufixo: extra sem sufixo, .config.bak
        # e subdir tambem sao varridos; ilegivel/binario/symlink
        # quebrado = FAIL (espelho do checker BT, vigia-1913).
        for cfg in sorted(cfg_dir.rglob("*")):
            if cfg.is_dir() and not cfg.is_symlink():
                continue
            rel = (f"{CONFIGS_DIR}/"
                   f"{cfg.relative_to(cfg_dir).as_posix()}")
            if rel in configs:
                continue
            try:
                configs[rel] = cfg.read_text()
            except (OSError, UnicodeDecodeError) as e:
                errors.append(f"config ilegivel: {rel} ({e})")
    # Build wiring must not bypass the config gate.
    if re.search(r"(?m)^\s*default\s+[ym]\b", kconfig):
        errors.append(f"{KCONFIG_FRAG}: default y/m would build the "
                      f"skeleton without a config flip")
    obj_lines = [ln.strip() for ln in makefile.splitlines()
                 if ln.strip() and not ln.strip().startswith("#")]
    if obj_lines != ["obj-$(CONFIG_MTK_CONNSYS_MT6899) "
                     "+= mtk-connsys-mt6899.o"]:
        errors.append(f"{MAKEFILE_FRAG}: builds outside "
                      f"CONFIG_MTK_CONNSYS_MT6899: {obj_lines}")
    k_syms = re.findall(r"(?m)^config\s+(\w+)", kconfig)
    if k_syms != ["MTK_CONNSYS_MT6899"] or re.search(
            r"(?m)^\s*(?:select|imply)\s+", kconfig):
        errors.append(f"{KCONFIG_FRAG}: symbols {k_syms!r} or "
                      f"select/imply would enable the combo "
                      f"without a config flip")

    blocks = {}
    for label, header in NODES.items():
        blocks[label] = node_block(dtsi, header)
        if blocks[label] is None:
            errors.append(f"{DTSI}: node {label} ({header}) not found")
    if errors:
        return errors
    consys, wifi, bt, connfem = (blocks[k] for k in
                                 ("consys", "wifi", "bt", "connfem"))

    # ---- invented hardware (unconditional, providers or not) ----
    top_nodes = [n for n, _ in direct_children(dtsi)]
    if top_nodes != ["consys", "bt"]:
        errors.append(f"{DTSI}: top-level nodes {top_nodes!r} "
                      f"(expected consys, bt; extra node is "
                      f"invented hardware)")
    for label, header in NODES.items():
        if dtsi.count(header) != 1:
            errors.append(f"{DTSI}: node header {header!r} "
                          f"x{dtsi.count(header)} (!= 1)")
    for rel, text in ((DTSI, dtsi), (RODIN, rodin),
                      (SOC_DTSI, soc_dtsi)):
        if GPS_NODE_RE.search(text):
            errors.append(f"{rel}: invented gps/gnss node or "
                          f"compatible (GPS lives in the combo, "
                          f"no node of its own)")
        if DELETE_NODE_RE.search(text):
            errors.append(f"{rel}: /delete-node/ of a pinned "
                          f"connsys label (pin target removed)")
    for rel, text in ((RODIN, rodin), (SOC_DTSI, soc_dtsi)):
        if FAMILY_NODE_RE.search(text):
            errors.append(f"{rel}: consys-family node header "
                          f"outside {DTSI} (duplicate/invented "
                          f"combo description)")
    for label, block in blocks.items():
        comps = re.findall(r'compatible\s*=\s*"([^"]+)"',
                           top_level(block))
        if comps != [COMPATIBLES[label]]:
            errors.append(f"{label}: compatible {comps!r} "
                          f"(expected [{COMPATIBLES[label]!r}] "
                          f"exactly once)")
    # lane2-2246: exact wifi DT shape, closed allowlist,
    # unconditional (not flip-gated).  The wiring denylist below
    # only named clocks/power-domains/resets on consys and
    # firmware/antenna/pinctrl on wifi, so clocks/power-domains/
    # resets or mediatek,flavor-bin on the wifi node itself
    # passed this gate while the binding rejects them.  Every
    # top-level statement of the brace-matched wifi body, in
    # order, and no child node: anything else is invented
    # wiring/data, providers or not.
    wifi_props = [s.strip().split("=", 1)[0].strip()
                  for s in top_level(wifi).split(";") if s.strip()]
    if wifi_props != ["compatible", "reg", "reg-names",
                      "interrupts", "emi-addr", "emi-size",
                      "emi-alignment", "emi-max-addr", "status"] \
            or direct_children(wifi):
        errors.append("wifi forma exata violada (allowlist "
                      "fechada, sem prop/filho extra): "
                      f"{wifi_props} filhos="
                      f"{[n for n, _ in direct_children(wifi)]}")
    # lote0371: consys/connfem exact shapes, unconditional like
    # wifi/bt -- the wiring denylist below never named dmas/
    # wakeup-source/*-supply on consys itself (PROVIDER_WIRING_RE
    # only scanned overrides/FEM children), so they armed the
    # node while status stayed "disabled".  lote0373: exactly two
    # shapes pass -- the disabled shape, and the audited provider
    # shape (the five provider props the flip gate below requires,
    # in this position/order; pinctrl-0 first on connfem).  The
    # provider shape alone grants nothing: wiring counts as a flip
    # below, so it still needs scpsys okay + probe beyond refuse,
    # and any partial/other/reordered prop stays unaudited wiring.
    consys_props = exact_props(consys)
    consys_base = ["compatible", "#thermal-sensor-cells",
                   "reg", "reg-names", "emi-addr", "emi-size",
                   "ro-bt-emi-size", "ro-gps-emi-size",
                   "ro-wifi-emi-size", "ro-emi-size",
                   "rw-emi-size", "emi-alignment",
                   "emi-max-addr", "ppb-emi-offset",
                   "#address-cells", "#size-cells", "status"]
    consys_provider = (consys_base[:4]
                       + ["power-domains", "clocks", "resets",
                          "firmware-name", "memory-region"]
                       + consys_base[4:])
    if consys_props not in (consys_base, consys_provider):
        errors.append(f"consys: top-level properties "
                      f"{consys_props!r} (exact allowlist; extra/"
                      f"duplicate/reordered prop is unaudited "
                      f"wiring)")
    connfem_props = exact_props(connfem)
    if connfem_props not in (["compatible", "status"],
                             ["pinctrl-0", "compatible", "status"]):
        errors.append(f"connfem: top-level properties "
                      f"{connfem_props!r} (expected exactly "
                      f"['compatible', 'status'] or the audited "
                      f"provider shape ['pinctrl-0', 'compatible', "
                      f"'status'])")
    # Duplicated EMI property: u32() reads the first, DTS merging
    # keeps the last -- the checked layout would not be the built
    # one.  Each EMI prop exactly once at consys/wifi top level.
    for label, block, props in (
            ("consys", consys,
             ("emi-addr", "emi-size", "ro-bt-emi-size",
              "ro-gps-emi-size", "ro-wifi-emi-size", "ro-emi-size",
              "rw-emi-size", "emi-alignment", "emi-max-addr",
              "ppb-emi-offset")),
            ("wifi", wifi,
             ("emi-addr", "emi-size", "emi-alignment",
              "emi-max-addr"))):
        top = top_level(block)
        for prop in props:
            n = len(re.findall(rf"(?<![\w-]){re.escape(prop)}"
                               rf"\s*=", top))
            if n != 1:
                errors.append(f"{label}: {prop} x{n} (!= 1, "
                              f"duplicate property decoy)")

    # ---- always-on data invariants -------------------------------------
    c_regs = [(n, int(a, 16), int(s, 16)) for n, a, s in re.findall(
        r'\{\s*"([a-z0-9_]+)",\s*(0x[0-9a-f]+),\s*(0x[0-9a-f]+)\s*\}',
        c_src)]
    regs = regs_of(consys.split("emi-addr")[0])
    if len(regs) != 25:
        errors.append(f"consys: {len(regs)} reg windows, expected 25")
    if [(a, s) for _, a, s in c_regs] != regs:
        errors.append("consys reg windows drift from driver-data table "
                      "(order/base/size)")
    consys_reg_names = [re.findall(r'"([^"]+)"', m)
                        for m in re.findall(
                            r"reg-names\s*=\s*([^;]+);",
                            top_level(consys))]
    if consys_reg_names != [[n for n, _, _ in c_regs]]:
        errors.append(f"consys reg-names {consys_reg_names!r} "
                      f"drift from driver-data table names")
    for i, (a, s) in enumerate(regs):
        if s == 0:
            errors.append(f"consys reg {i}: zero size")
        for b, t in regs[i + 1:]:
            if a < b + t and b < a + s:
                errors.append(f"consys reg windows overlap: "
                              f"{a:#x}+{s:#x} vs {b:#x}+{t:#x}")

    emi = {p: u32(consys, p) for p in
           ("emi-addr", "emi-size", "ro-bt-emi-size", "ro-gps-emi-size",
            "ro-wifi-emi-size", "ro-emi-size", "rw-emi-size",
            "emi-alignment", "emi-max-addr", "ppb-emi-offset")}
    if any(v is None for v in emi.values()):
        errors.append(f"consys EMI properties missing: "
                      f"{[k for k, v in emi.items() if v is None]}")
    else:
        if (emi["ro-bt-emi-size"] + emi["ro-gps-emi-size"]
                + emi["ro-wifi-emi-size"] != emi["ro-emi-size"]):
            errors.append("EMI ro parts do not sum to ro-emi-size")
        if (emi["ro-emi-size"] + emi["rw-emi-size"]
                + emi["emi-alignment"] != emi["emi-size"]):
            errors.append("EMI ro+rw+alignment != emi-size")
        align = emi["emi-alignment"]
        if not align or align & (align - 1):
            errors.append("EMI alignment is not a power of two")
        if emi["ppb-emi-offset"] >= emi["emi-size"]:
            errors.append("EMI ppb-emi-offset outside carveout")
        if emi["emi-max-addr"] < emi["emi-size"]:
            errors.append("EMI emi-max-addr < emi-size")
        if align and emi["emi-size"] % align:
            errors.append("EMI emi-size not a multiple of alignment")
        for prop, field in EMI_FIELDS:
            m = re.search(rf"\.{field} = (0x[0-9a-f]+)", c_src)
            if not m or int(m.group(1), 16) != emi[prop]:
                errors.append(f"EMI {prop} drifts from C table "
                              f"(.{field})")

    w_emi = {p: u32(wifi, p) for p in
             ("emi-addr", "emi-size", "emi-alignment", "emi-max-addr")}
    if any(v is None for v in w_emi.values()):
        errors.append("wifi EMI properties missing")
    elif (not w_emi["emi-alignment"]
          or w_emi["emi-alignment"] & (w_emi["emi-alignment"] - 1)
          or w_emi["emi-max-addr"] < w_emi["emi-size"]):
        errors.append("wifi EMI layout inconsistent "
                      "(alignment/size/max-addr)")

    irqs = {}
    for label, block, field in (("wifi", wifi, "wifi_irqs"),
                                ("bt", bt, "bt_irqs")):
        found = re.findall(r"GIC_SPI (\d+) (IRQ_TYPE_\w+)", block)
        irqs[label] = [int(n) for n, _ in found]
        if len(found) != 2 or any(t != "IRQ_TYPE_LEVEL_HIGH"
                                  for _, t in found):
            errors.append(f"{label}: expected 2 LEVEL_HIGH GIC SPIs, "
                          f"got {found}")
        m = re.search(rf"\.{field} = \{{ (\d+), (\d+) \}}", c_src)
        if not m or [int(m.group(1)), int(m.group(2))] != irqs[label]:
            errors.append(f"{label} IRQs drift from driver-data table")
    if len(set(irqs.get("wifi", []) + irqs.get("bt", []))) != 4:
        errors.append(f"wifi/bt IRQs not 4 distinct SPIs: {irqs}")

    bt_regs = [(0x18800000, 0x1000), (0x18000000, 0x1000),
               (0x18001000, 0x1000), (0x18051000, 0x1000),
               (0x18060000, 0x1000), (0x18812000, 0x1000),
               (0x10001000, 0x1000)]
    if regs_of(bt.split("interrupts")[0]) != bt_regs:
        errors.append("bt: reg windows drift from vendor "
                      f"{regs_of(bt.split('interrupts')[0])}")
    # Exact bt shape, unconditional: the denylist below only names
    # known arming props, so resets/*-supply/vendor knobs, a drifted
    # or duplicated reg-names, or a child smuggled into the &bt
    # override (DTS merging applies it while status stays disabled)
    # passed this gate.  Allowlist the whole node and its override.
    bt_props = top_props(bt)
    if bt_props != BT_PROPS:
        errors.append(f"bt: top-level properties {bt_props!r} "
                      f"(expected exactly {BT_PROPS!r}; extra, "
                      f"duplicate or reordered prop is unaudited "
                      f"wiring)")
    bt_reg_names = [re.findall(r'"([^"]+)"', m) for m in re.findall(
        r"reg-names\s*=\s*([^;]+);", top_level(bt))]
    if bt_reg_names != [BT_REG_NAMES]:
        errors.append(f"bt reg-names {bt_reg_names!r} (expected "
                      f"exactly [{BT_REG_NAMES!r}] once)")
    # lote0371: every label's override, not just &bt -- a
    # compatible swap, /delete-property/ or enabled child in
    # &consys/&wifi/&connfem merged unaudited while the status
    # pin stayed "disabled".
    for label in NODES:
        for body in override_blocks(rodin, label):
            over_props = exact_props(body)
            over_kids = [n for n, _ in direct_children(body)]
            if over_props != ["status"] or over_kids:
                errors.append(
                    f"&{label} override properties "
                    f"{over_props!r} children {over_kids!r} in "
                    f"{RODIN} (expected exactly ['status'], no "
                    f"child; merging would apply the rest "
                    f"unaudited)")

    # Every direct connfem child, whatever its property order: an
    # extra child (epa-elna, a 7th FEM with pid before vid, ...) is
    # drift, not something the vid/pid regex may silently skip.
    fem_children = direct_children(connfem)
    for name, body in fem_children:
        fem_props = exact_props(body)
        fem_kids = [n for n, _ in direct_children(body)]
        if fem_props != ["vid", "pid", "status"] or fem_kids:
            errors.append(f"connfem child {name}: properties "
                          f"{fem_props!r} children {fem_kids!r} "
                          f"(expected exactly vid/pid/status, "
                          f"no child)")
    dts_fem = [(name, u32(body, "vid"), u32(body, "pid"))
               for name, body in fem_children]
    c_fem = [(n, int(v), int(p)) for n, v, p in re.findall(
        r'\{\s*"([a-z0-9]+)",\s*(\d+),\s*(\d+)\s*\}', c_src)]
    if dts_fem != c_fem or len(dts_fem) != 6 \
            or any(v is None or p is None for _, v, p in dts_fem):
        errors.append(f"connfem FEM ids drift from C table: "
                      f"dts={dts_fem} c={c_fem}")
    if len({(v, p) for _, v, p in dts_fem}) != len(dts_fem):
        errors.append("connfem FEM vid/pid pairs not unique")

    # lote0387: every file rodin.dts includes is part of the built
    # DT; a connsys override/gps node/delete/bt-uart child in any
    # of them merges exactly like one in rodin.dts, so the pins
    # above are only meaningful if no other fragment reopens the
    # combo.  Overrides of the family live in rodin.dts only.
    for path, text in sorted(dts_include_graph(root, errors).items(),
                             key=lambda kv: str(kv[0])):
        try:
            rel = path.relative_to(root.resolve()).as_posix()
        except ValueError:
            rel = str(path)
        if PATH_REF_RE.search(text):
            errors.append(f"{rel}: referencia por path a no "
                          f"connsys (override sem label, fora da "
                          f"auditoria &label)")
        if rel == RODIN:
            continue
        for label in NODES:
            if override_blocks(text, label):
                errors.append(f"{rel}: &{label} override fora de "
                              f"{RODIN} (fragmento incluido "
                              f"reabre o combo apos o pin)")
        if GPS_NODE_RE.search(text):
            errors.append(f"{rel}: invented gps/gnss node or "
                          f"compatible em fragmento incluido")
        if DELETE_NODE_RE.search(text):
            errors.append(f"{rel}: /delete-node/ of a pinned "
                          f"connsys label em fragmento incluido")
        if rel != DTSI and FAMILY_NODE_RE.search(text):
            errors.append(f"{rel}: consys-family node header "
                          f"em fragmento incluido")
        for n in range(4):
            if any(UART_BAD_RE.search(b)
                   for b in override_blocks(text, f"uart{n}")):
                errors.append(f"{rel}: bt-uart wiring on uart{n} "
                              f"em fragmento incluido")

    # ---- flip detection -------------------------------------------------
    flips = []
    # Provider armed alone is partial arming: any scpsys/hfrpsys
    # controller or power-domain status != "disabled" is a flip
    # that needs the full provider set below, never a free pass
    # while the combo nodes stay disabled.
    scp_statuses = re.findall(r'status\s*=\s*"([^"]+)"', scpsys)
    if not scp_statuses or any(s != "disabled"
                               for s in scp_statuses):
        flips.append(f"scpsys provider statuses {scp_statuses!r} "
                     f"in {SCPSYS} (provider armed alone)")
    for label, block in blocks.items():
        sts = top_statuses(block)
        if sts != ["disabled"]:
            flips.append(f"{label} status={sts!r} in {DTSI} "
                         f"(must be exactly one \"disabled\")")
    for label in NODES:
        overs = override_blocks(rodin, label)
        if not overs:
            flips.append(f"&{label} override missing in {RODIN} "
                         f"(disabled pin removed)")
        for body in overs:
            # Every override block must re-pin disabled exactly once:
            # a later &wifi { status = "okay"; };, a
            # /delete-property/ status; or a provider-only block
            # after the pin would otherwise win DTS merging unseen.
            if top_statuses(body) != ["disabled"]:
                flips.append(f"&{label} override in {RODIN} does not "
                             f"pin status=\"disabled\" exactly once: "
                             f"{body.strip()[:60]!r}")
    for name, body in fem_children:
        sts = top_statuses(body)
        if sts != ["disabled"]:
            flips.append(f"connfem child {name} status={sts!r} "
                         f"(must be explicitly disabled)")
    # Extra child nodes under consys/wifi/bt are new hardware
    # descriptions; they count as a flip, not silent data.
    consys_kids = [n for n, _ in direct_children(consys)]
    if consys_kids != ["wifi", "connfem"]:
        flips.append(f"consys children {consys_kids!r} "
                     f"(expected wifi, connfem)")
    for label, block in (("wifi", wifi), ("bt", bt)):
        kids = [n for n, _ in direct_children(block)]
        if kids:
            flips.append(f"{label} children {kids!r} (expected none)")
    # Provider wiring is part of the flip: it may only land together
    # with the full provider set below, never piecemeal while the
    # nodes claim to be disabled.  Top-level only, comments stripped.
    wiring = {
        "power-domains on consys":
            re.search(r"power-domains\s*=", top_level(consys)),
        "clocks on consys":
            re.search(r"(?<![\w-])clocks\s*=", top_level(consys)),
        "resets on consys":
            re.search(r"(?<![\w-])resets\s*=", top_level(consys)),
        "memory-region on consys":
            re.search(r"memory-region\s*=", top_level(consys)),
        "firmware-name on consys/wifi/bt":
            any(re.search(r"firmware-name\s*=", top_level(b))
                for b in (consys, wifi, bt)),
        "pinctrl-0 on connfem":
            re.search(r"pinctrl-[0-9]+\s*=", top_level(connfem)),
        "antenna/coex/SAR prop on consys/wifi/bt/connfem":
            any(ANTENNA_COEX_SAR_RE.search(top_level(b))
                for b in (consys, wifi, bt, connfem)),
        "pinctrl on consys/wifi/bt":
            any(re.search(r"pinctrl-[0-9]+\s*=", top_level(b))
                for b in (consys, wifi, bt)),
        "nonzero consys emi-addr": (emi.get("emi-addr") or 0) != 0,
        "nonzero wifi emi-addr": (w_emi.get("emi-addr") or 0) != 0,
        # bt-uart arming set on bt itself (binding already rejects
        # these via unevaluatedProperties; this gate must too).
        **{f"{p} on bt": re.search(rf"{p}\s*=", top_level(bt))
           for p in ("clocks", "power-domains", "dmas", "max-speed",
                     "current-speed")},
        "pinctrl on bt": re.search(r"pinctrl-[0-9]+\s*=",
                                   top_level(bt)),
        "gpios on bt": re.search(r"[\w-]+-gpios\s*=", top_level(bt)),
        "wakeup-source on bt": re.search(r"wakeup-source\b",
                                         top_level(bt)),
    }
    # No BT-UART transport may be described on any UART while the
    # combo is fail-closed: no bluetooth child, baud ceiling,
    # wakeup GPIO/source or APDMA consumer in the SoC node or in
    # any rodin override (uart0 stays the plain console).
    uart_bad = UART_BAD_RE
    for n, addr in enumerate((0x11001000, 0x11002000, 0x11003000,
                              0x11004000)):
        ublock = node_block(soc_dtsi, f"uart{n}: serial@{addr:x} {{")
        bodies = [ublock or ""] + override_blocks(rodin, f"uart{n}")
        if ublock is None or not override_blocks(rodin, f"uart{n}"):
            flips.append(f"uart{n} node/override missing")
        if any(re.search(uart_bad, b) for b in bodies):
            flips.append(f"bt-uart wiring on uart{n}")
    flips += [f"provider wiring: {name}"
              for name, present in wiring.items() if present]
    for name, body in fem_children:
        if ANTENNA_COEX_SAR_RE.search(body) or \
                re.search(r"pinctrl-[0-9]+\s*=", body):
            flips.append(f"antenna/coex/SAR prop on connfem child {name}")
    for label in NODES:
        for body in override_blocks(rodin, label):
            if ANTENNA_COEX_SAR_RE.search(body) or \
                    re.search(r"pinctrl-[0-9]+\s*=", body):
                flips.append(f"antenna/coex/SAR prop in &{label} "
                             f"override in {RODIN}")
            if PROVIDER_WIRING_RE.search(body):
                flips.append(f"provider/firmware wiring in &{label} "
                             f"override in {RODIN}")
    for name, body in fem_children:
        if PROVIDER_WIRING_RE.search(body):
            flips.append(f"provider/firmware wiring on connfem "
                         f"child {name}")

    for sym, rel in PINNED_OFF:
        # Anchored exact line only: "# nota: # CONFIG_BT is not set"
        # or a trailing-comment variant is prose, not a pin.
        if not re.search(rf"^# CONFIG_{sym} is not set$",
                         configs[rel], re.M):
            flips.append(f"CONFIG_{sym} not pinned off in {rel}")
    for rel, text in configs.items():
        for sym in FLIP_SYMBOLS:
            # Spaces around '=' and a trailing comment still count
            # as enabled, exactly as BT_FLIP_RE already treated BT.
            if re.search(rf"^\s*(?:export\s+)?CONFIG_{sym}"
                         rf"\s*=\s*[\"']?[ymYM].*$", text, re.M):
                flips.append(f"CONFIG_{sym} enabled in {rel}")
        for sym in BT_FLIP_RE.findall(text):
            flips.append(f"CONFIG_{sym} enabled in {rel}")
        for sym in WIFI_FM_FLIP_RE.findall(text):
            flips.append(f"CONFIG_{sym} enabled in {rel}")
        for sym in GPS_FLIP_RE.findall(text):
            flips.append(f"CONFIG_{sym} enabled in {rel}")

    if not flips:
        # Fail-closed state: probe must still refuse and touch nothing.
        # Probe-scoped: validate_dt tambem retorna -EOPNOTSUPP, entao
        # presenca no arquivo nao prova recusa do probe (lane34).
        if not probe_returns_ok(c_src):
            errors.append("probe no longer refuses with -EOPNOTSUPP "
                          "while nodes/config stay disabled")
        if not probe_returns_ok(c_src):
            errors.append("probe returns must all be -E* (guarded "
                          "ret only) ending in -EOPNOTSUPP; early "
                          "return 0 binds while fail-closed")
        for banned in BANNED_CALLS:
            m = re.search(rf"\b(?:devm_)?{banned}\s*\(", c_src + h_src)
            if m:
                errors.append(f"driver calls {m.group(0)}...) while "
                              f"fail-closed")
        return errors

    # ---- a flip needs every provider + firmware -------------------------
    scpsys_block = node_block(scpsys, "scpsys: power-controller@1c001000 {")
    providers = {
        "power-domains (scpsys CONN) on consys":
            wiring["power-domains on consys"],
        "scpsys controller enabled":
            scpsys_block is not None
            and top_statuses(scpsys_block) == ["okay"],
        "clocks on consys": wiring["clocks on consys"],
        "resets on consys": wiring["resets on consys"],
        "ANTSEL pinctrl-0 on connfem": wiring["pinctrl-0 on connfem"],
        "firmware-name on consys/wifi/bt":
            wiring["firmware-name on consys/wifi/bt"],
        "real EMI carveout (memory-region or emi-addr != 0)":
            wiring["memory-region on consys"]
            or wiring["nonzero consys emi-addr"],
        # So o corpo do probe conta: validate_dt recusar nao e bind,
        # e probe que retorna 0 com validate recusando e bind real.
        "probe beyond validate-and-refuse":
            probe_body(c_src) is not None
            and not probe_returns_ok(c_src),
    }
    missing = [name for name, ok in providers.items() if not ok]
    if missing:
        errors.append("connsys flip without providers/firmware: "
                      + "; ".join(flips)
                      + " | missing: " + "; ".join(missing))
    return errors


def main(argv):
    root = (pathlib.Path(argv[1]) if len(argv) > 1
            else pathlib.Path(__file__).resolve().parents[1])
    errors = check(root)
    if errors:
        for e in errors:
            print(f"FAIL: {e}")
        return 1
    print("PASS: connsys wifi/bt/connfem disabled, 25 reg windows, "
          "EMI/IRQs/FEM consistent, combo/wifi/bt config off, "
          "probe fail-closed (NAO-FLASHABLE, HW=0)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
