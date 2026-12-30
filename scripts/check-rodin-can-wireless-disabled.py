#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Fail-closed CAN/wireless fence for rodin (MT6899), Linux 7.3.

NAO-FLASHABLE, HW=0. The MT6899/rodin DTS has no CAN controller node
and the connsys wifi/bt nodes are status="disabled", yet rodin_defconfig
shipped CONFIG_CAN=m plus foreign-SoC CAN drivers (FlexCAN/Xilinx/
M_CAN/MCP251xFD), PHY_CAN_TRANSCEIVER and an orphan RFKILL/RFKILL_GPIO
while BT/CFG80211/MAC80211 were pinned off. mini-build only proved the
symbols it was given resolve, so the leak passed CI. This checker is
the denylist: any CAN/RFKILL enablement in the defconfig, the seed-off
mirror or any config fragment is a FAIL, and the off-pins must be
explicit (absence is not proof: a future select could re-arm them).
NFC core =m is deliberately untouched (check-rodin-nfc-ese.py owns it).
"""
import argparse
import pathlib
import re
import sys

DEFCONFIG = "arch/arm64/configs/rodin_defconfig"
SEED = "arch/arm64/configs/seed-off.config"
# Explicit off-pins required in both the defconfig and its seed mirror.
PINNED_OFF = [
    "CAN", "CAN_VCAN", "CAN_FLEXCAN", "CAN_SLCAN", "CAN_XILINXCAN",
    "CAN_M_CAN", "CAN_M_CAN_PLATFORM", "CAN_MCP251XFD",
    "PHY_CAN_TRANSCEIVER", "RFKILL", "RFKILL_GPIO",
    "BT", "CFG80211", "MAC80211",
    # Vendor connsys combo: the actual rodin wifi/bt enable path.
    # None of these names matches the generic prefixes below, so
    # without pinning them a fragment could flip the combo on
    # while BT/CFG80211/MAC80211 stay off and this fence passed.
    "MTK_COMBO", "MTK_COMBO_CHIP_CONSYS_6899", "MTK_CONNSYS_MT6899",
    "MTK_WIFI_BT_MT6899", "RODIN_CONNSYS_WIFI_BT",
]
# Prefixes that must never be =y/=m anywhere under configs/ (CAN_*
# drivers, RFKILL*, wireless stack). BT_*/WLAN_* sub-symbols are only
# reachable with BT/CFG80211 on, but pin them too: a fragment flipping
# a leaf must fail here, not rely on Kconfig dropping it silently.
# WLAN/WIRELESS take no trailing underscore: the exact menuconfig
# gates (CONFIG_WLAN=y selects WIRELESS_EXT) and the WEXT/LIB80211
# leaves must fail too, not just their WLAN_*/WIRELESS_* children.
BANNED_PREFIXES = ("CAN_", "RFKILL", "BT_", "WLAN", "CFG80211",
                   "MAC80211", "PHY_CAN", "WIRELESS", "WEXT_",
                   "LIB80211", "MTK_COMBO", "MTK_WIFI",
                   "MTK_CONNSYS")
BANNED_EXACT = {"CAN", "BT", "RODIN_CONNSYS_WIFI_BT"}
SYM_RE = re.compile(r"^(CONFIG_[A-Z0-9_]+)=(.*)$")
OFF_RE = re.compile(r"^# (CONFIG_[A-Z0-9_]+) is not set$")


def parse(text):
    """Return (enabled dict, off set, duplicates list)."""
    enabled, off, seen, dups = {}, set(), set(), []
    for line in text.splitlines():
        m = SYM_RE.match(line) or OFF_RE.match(line)
        if not m:
            continue
        sym = m.group(1)
        if sym in seen:
            dups.append(sym)
        seen.add(sym)
        if "=" in line:
            enabled[sym] = m.group(2)
        else:
            off.add(sym)
    return enabled, off, dups


def banned(sym):
    name = sym.removeprefix("CONFIG_")
    return name in BANNED_EXACT or name.startswith(BANNED_PREFIXES)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    root = pathlib.Path(ap.parse_args().root)
    fails = []

    def check(cond, msg):
        print(("OK  " if cond else "FAIL") + f" {msg}")
        if not cond:
            fails.append(msg)

    cfgdir = root / "arch/arm64/configs"
    # Recursive: a fragment/defconfig in a configs/ subdir is still a
    # config entry point (merge_config.sh / make *_defconfig), so a
    # top-level-only glob let configs/fragments/evil.config arm
    # CAN/BT unseen. Scan every *.config and *_defconfig below
    # configs/, not just the top level.
    files = sorted({*cfgdir.rglob("*.config"),
                    *cfgdir.rglob("*_defconfig")}) \
        if cfgdir.is_dir() else []
    defconfig = root / DEFCONFIG
    if defconfig.is_file() and defconfig not in files:
        files.append(defconfig)
    check(bool(files), f"{len(files)} config files under configs/")
    for path in files:
        rel = path.relative_to(root)
        enabled, off, dups = parse(path.read_text(errors="strict"))
        check(not dups, f"{rel}: no duplicate symbols (found={dups})")
        # Fail-closed on any banned "=value" other than exactly "n":
        # a splice ("CONFIG_CAN=\" + newline + "y"), quoted,
        # uppercase, numeric or trailing-junk values slip past a
        # first-character y/m test, yet must not rely on Kconfig
        # dropping the malformed line silently. Off is the
        # "# CONFIG_X is not set" form (or explicit "=n").
        bad = sorted(s for s, v in enabled.items()
                     if banned(s) and v.strip() != "n")
        check(not bad, f"{rel}: no CAN/RFKILL/wireless enabled "
                       f"(found={bad})")
        if str(rel) in (DEFCONFIG, SEED):
            missing = [s for s in PINNED_OFF
                       if f"CONFIG_{s}" not in off]
            check(not missing,
                  f"{rel}: explicit off-pins present (missing={missing})")
    for rel in (DEFCONFIG, SEED):
        check((root / rel).is_file(), f"{rel} exists")

    if fails:
        print(f"\nFAIL: {len(fails)} check(s) -- CAN/wireless fence broken")
        return 1
    print("\nverify OK: CAN/RFKILL/wireless pinned off, NAO-FLASHABLE")
    return 0


if __name__ == "__main__":
    sys.exit(main())
