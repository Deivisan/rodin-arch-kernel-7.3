#!/usr/bin/env python3
# Fail-closed checker: rodin (MT6899) 7.3 defconfig power actuation.
# NAO-FLASHABLE, HW=0. No allowlist and no proof-file bypass: while
# HW=0, actuation without a measured provider is a hard FAIL. A
# future lane that proves a provider edits this checker and the
# defconfig together, in the open -- it never passes a flag.
#
# Usage:
#   check-rodin-defconfig-power.py [defconfig] [--fragments DIR]
# Defaults: arch/arm64/configs/rodin_defconfig relative to repo root
# (parent of scripts/). Exit 0 = PASS, 1 = FAIL, 2 = usage/IO error.
# Warnings (known non-power fragment divergences) never mask a FAIL.
import pathlib
import re
import sys

# Exact symbols that must be explicitly off (=y/=m is FAIL; absent is
# FAIL too for the defconfig itself -- explicit "is not set" is the
# audit trail, savedefconfig may drop it only after olddefconfig
# regen proves the resolved .config keeps it off).
HARD_OFF = frozenset("""
THERMAL_EMULATION THERMAL_GOV_USER_SPACE THERMAL_GOV_BANG_BANG
THERMAL_GOV_POWER_ALLOCATOR CPU_THERMAL
CPU_IDLE_THERMAL DEVFREQ_THERMAL CPU_FREQ_GOV_USERSPACE
DEVFREQ_GOV_USERSPACE ARM_MEDIATEK_CCI_DEVFREQ PM_USERSPACE_AUTOSLEEP
PM_WAKELOCKS HIBERNATION POWERCAP IDLE_INJECT DTPM DTPM_CPU
DTPM_DEVFREQ BATTERY_SBS BATTERY_MAX17042 CPUFREQ_DT
CPUFREQ_DT_PLATDEV ARM_SCPI_CPUFREQ ARM_MEDIATEK_CPUFREQ
ARM_SCMI_CPUFREQ ACPI_CPPC_CPUFREQ REMOTEPROC REMOTEPROC_CDEV
MTK_SCP RPMSG_CHAR RPMSG_CTRL PSTORE_CONSOLE PSTORE_PMSG
PSTORE_RAM BT CFG80211 MAC80211 MAC80211_LEDS SYSCON_REBOOT_MODE
NVMEM_REBOOT_MODE SPMI SPMI_MTK_PMIF MTK_PMIC_WRAP MTK_SVS
KEYBOARD_MTK_PMIC TYPEC_MT6360 RTC_DRV_MT6397 ARM_SCMI_PROTOCOL
ARM_SCMI_TRANSPORT_VIRTIO ARM_SCPI_PROTOCOL COMMON_CLK_SCMI
COMMON_CLK_SCPI CMA_DEBUGFS DMABUF_HEAPS_CMA
TOUCHSCREEN_GOODIX USB_DWC3 USB_DWC2 I2C_CHARDEV SPI_SPIDEV UIO
VFIO VFIO_PCI KEYBOARD_ADC IIO NVMEM MTK_THERMAL MTK_LVTS_THERMAL
NVMEM_LAYOUT_SL28_VPD NVMEM_RMEM EEPROM_AT24 EEPROM_AT25
""".split())

# Families: any member =y/=m is FAIL, including symbols added later
# (a new CHARGER_*/REGULATOR_*/MFD_*/BT_* part is actuation until a
# provider is proven). Explicit-off lines for known members are
# required by HARD_OFF / the purge fragment, not for every future
# member, so family members may be absent.
FAMILY_PREFIXES = ("CHARGER_", "REGULATOR_", "MFD_", "BT_",
                   "POWER_RESET_", "THERMAL_GOV_", "PSTORE_",
                   "REMOTEPROC_")
# Foreign watchdogs: only the MediaTek one is the rodin provider.
# Passive thermal reporting only (no cooler registered, HW=0):
# step_wise governor + netlink cannot actuate without cooling device.
THERMAL_PASSIVE_OK = frozenset({"THERMAL_GOV_STEP_WISE", "THERMAL_NETLINK"})
WATCHDOG_OK = frozenset({"WATCHDOG", "MEDIATEK_WATCHDOG",
                         "WQ_WATCHDOG"})
# Local (non-vanilla) symbols: module-only if present, never =y.
MODULE_ONLY = frozenset("""
ARM_MEDIATEK_CPUFREQ_HW MTK_SCP_MT6899 LEDS_AW21024
TOUCHSCREEN_FOCALTECH_FT3683G MTK_CONNSYS_MT6899
DRM_MEDIATEK_DSI_MT6899 PHY_MTK_MIPI_DPHY_MT6899
""".split())
REQUIRED = {
    "ARCH_MEDIATEK": "y", "MEDIATEK_WATCHDOG": "n", "WATCHDOG": "n",  # lane08: watchdog OFF fail-closed
    "COMMON_CLK_MT6899": "y", "PINCTRL_MT6899": "y",
    "CPU_FREQ": "y", "CPU_FREQ_GOV_SCHEDUTIL": "y",
    # Read-only gauge, fragment charger-battery: core+transport as
    # modules. Core =y without _I2C (old defconfig) probes nothing
    # useful and hides the missing transport; _I2C alone is orphan.
    "BATTERY_BQ27XXX": "m", "BATTERY_BQ27XXX_I2C": "m",
    "TOUCHSCREEN_GOODIX_BERLIN_SPI": "m",
    # Lane21 orfaos: pai THERMAL explicito (passivo, fragmento
    # cpufreq-cooling); LVTS off (sob if MTK_THERMAL, off);
    # IIO/NVMEM off (HARD_OFF).
    "THERMAL": "y",
}
# Parent off => child =y/=m is an orphan Kconfig would silently
# drop (or worse, resurrect via select): FAIL, do not rely on drop.
ORPHAN_CHILDREN = {
    "BT": ("BT_",), "MAC80211": ("MAC80211_",), "DTPM": ("DTPM_",),
    "REMOTEPROC": ("REMOTEPROC_",), "CPUFREQ_DT": ("CPUFREQ_DT_",),
}
# Lane21: filhos exatos cujo pai tem de estar explicito no defconfig
# completo (fragmento e espelho parcial, nao standalone: nao se
# aplica a fragmento). Pai off/ausente + filho =y/=m = orfao que o
# Kconfig descartaria em silencio no olddefconfig.
ORPHAN_EXACT = {
    "IIO": ("KEYBOARD_ADC",),
    "THERMAL": ("THERMAL_NETLINK",),
    "MTK_THERMAL": ("MTK_LVTS_THERMAL",),
    "NVMEM": ("NVMEM_LAYOUT_SL28_VPD", "NVMEM_RMEM",
              "EEPROM_AT24", "EEPROM_AT25", "NVMEM_MTK_EFUSE"),
}
# Fragment-vs-defconfig divergences that are NOT power actuation and
# are already owned by other lanes (infra =y vs =m, media/IIO core).
# Reported as WARN so they stay visible; anything not listed here
# and not already a hard FAIL is also a WARN, never silently OK.
KNOWN_WARN = frozenset("""
MEDIA_SUPPORT IIO IIO_BUFFER IIO_KFIFO_BUF MAILBOX PCI
PCIE_MEDIATEK_GEN3 USB USB_XHCI_HCD USB_XHCI_MTK USB_MTU3
USB_MTU3_DUAL_ROLE USB_ROLE_SWITCH PHY_MTK_TPHY PHY_MTK_XSPHY
TYPEC I2C I2C_MT65XX SPI SPI_MT65XX PINCTRL PINCTRL_MTK
PINCTRL_MTK_V2 GPIOLIB COMMON_CLK CLKDEV_LOOKUP PM
PM_GENERIC_DOMAINS MTK_SCPSYS_PM_DOMAINS PM_OPP POWER_SUPPLY
GENERIC_PHY GENERIC_PHY_MIPI_DPHY INPUT_TOUCHSCREEN
TOUCHSCREEN_GOODIX_BERLIN_CORE TOUCHSCREEN_GOODIX_BERLIN_I2C
""".split())

SET_RE = re.compile(r"^CONFIG_([A-Z0-9_]+)=(.+)$")
OFF_RE = re.compile(r"^# CONFIG_([A-Z0-9_]+) is not set$")


def parse(text, label, errors):
    """Return {sym: value}; malformed/duplicate lines are errors."""
    cfg = {}
    if not text.strip():
        errors.append(f"{label}: empty file")
        return cfg
    for lineno, line in enumerate(text.splitlines(), 1):
        line = line.strip()
        if not line or (line.startswith("#") and not OFF_RE.match(line)):
            continue
        m = SET_RE.match(line) or OFF_RE.match(line)
        if not m:
            errors.append(f"{label}:{lineno}: malformed line: {line!r}")
            continue
        sym = m.group(1)
        val = m.group(2).strip() if SET_RE.match(line) else "n"
        if sym in cfg:
            errors.append(f"{label}:{lineno}: duplicate CONFIG_{sym}")
        if val in ("y", "m", "n"):
            pass
        elif re.fullmatch(r'"[^"]*"|-?[0-9]+|0x[0-9a-fA-F]+', val):
            pass
        else:  # "false", "yes", bool-as-int games, empty, junk
            errors.append(f"{label}:{lineno}: bad value CONFIG_{sym}={val!r}")
        cfg[sym] = val
    return cfg


def check_cfg(cfg, label, errors, require_explicit_off):
    for sym in sorted(HARD_OFF):
        val = cfg.get(sym)
        if val in ("y", "m"):
            errors.append(f"{label}: CONFIG_{sym}={val} actuation "
                          "without provider/proof (HW=0)")
        elif val is None and require_explicit_off:
            errors.append(f"{label}: CONFIG_{sym} absent, want "
                          "explicit 'is not set'")
    for sym, val in sorted(cfg.items()):
        if val not in ("y", "m"):
            continue
        if sym.startswith(FAMILY_PREFIXES) and sym not in THERMAL_PASSIVE_OK:
            errors.append(f"{label}: CONFIG_{sym}={val} in purged "
                          "family (charger/regulator/mfd/bt/"
                          "power-reset/thermal-gov/pstore/remoteproc)")
        if sym.endswith("_WATCHDOG") and sym not in WATCHDOG_OK:
            errors.append(f"{label}: CONFIG_{sym}={val} foreign "
                          "watchdog, only MEDIATEK_WATCHDOG is rodin")
        if sym in MODULE_ONLY and val == "y":
            errors.append(f"{label}: CONFIG_{sym}=y local symbol "
                          "must be =m or off, never built-in")
    for parent, prefixes in ORPHAN_CHILDREN.items():
        if cfg.get(parent) in ("y", "m"):
            continue
        for sym, val in sorted(cfg.items()):
            if val in ("y", "m") and sym != parent and \
                    sym.startswith(prefixes):
                errors.append(f"{label}: CONFIG_{sym}={val} orphan "
                              f"under CONFIG_{parent} off/absent")
    if require_explicit_off:
        for parent, children in ORPHAN_EXACT.items():
            if cfg.get(parent) in ("y", "m"):
                continue
            for sym in children:
                if cfg.get(sym) in ("y", "m"):
                    errors.append(f"{label}: CONFIG_{sym}="
                                  f"{cfg[sym]} orphan under "
                                  f"CONFIG_{parent} off/absent")
    # Gauge pair, wherever either half appears.
    core, i2c = cfg.get("BATTERY_BQ27XXX"), cfg.get("BATTERY_BQ27XXX_I2C")
    if (core is None) != (i2c is None):
        errors.append(f"{label}: gauge pair split "
                      f"(BQ27XXX={core}, BQ27XXX_I2C={i2c})")
    elif core is not None and (core, i2c) != ("m", "m"):
        errors.append(f"{label}: gauge must be =m+=m, got "
                      f"{core}+{i2c}")


def main(argv):
    args = [a for a in argv[1:] if not a.startswith("--")]
    frag_dir = None
    if "--fragments" in argv:
        i = argv.index("--fragments")
        if i + 1 >= len(argv):
            print("FAIL: --fragments needs a directory", file=sys.stderr)
            return 2
        frag_dir = pathlib.Path(argv[i + 1])
        args = [a for a in args if a != argv[i + 1]]
    if len(args) > 1 or any(a.startswith("--") for a in argv[1:]
                            if a != "--fragments"):
        print(__doc__, file=sys.stderr)
        return 2
    root = pathlib.Path(__file__).resolve().parent.parent
    defconfig = pathlib.Path(args[0]) if args else \
        root / "arch/arm64/configs/rodin_defconfig"
    errors, warnings = [], []
    try:
        text = defconfig.read_text()
    except OSError as exc:
        print(f"FAIL: cannot read defconfig: {exc}", file=sys.stderr)
        return 2
    if "NAO-FLASHABLE" not in text:
        errors.append("defconfig: NAO-FLASHABLE header missing")
    cfg = parse(text, defconfig.name, errors)
    check_cfg(cfg, defconfig.name, errors, require_explicit_off=True)
    for sym, want in sorted(REQUIRED.items()):
        if cfg.get(sym) != want:
            errors.append(f"defconfig: CONFIG_{sym}={cfg.get(sym)} "
                          f"want ={want}")
    if cfg.get("LOCALVERSION") != '"-rodin-7.3-nao-flashable"':
        errors.append("defconfig: LOCALVERSION is not "
                      "-rodin-7.3-nao-flashable")
    if frag_dir is not None:
        if not frag_dir.is_dir():
            print(f"FAIL: fragments dir missing: {frag_dir}",
                  file=sys.stderr)
            return 2
        frags = sorted(frag_dir.glob("*.config"))
        if not frags:
            errors.append(f"fragments: no *.config in {frag_dir}")
        seen = {}
        for frag in frags:
            fcfg = parse(frag.read_text(), frag.name, errors)
            # A fragment may not resurrect purged actuation, and
            # fragments may not disagree with each other (merge
            # order must never decide the result).
            check_cfg(fcfg, frag.name, errors,
                      require_explicit_off=False)
            for sym, val in sorted(fcfg.items()):
                if sym in seen and seen[sym][1] != val:
                    errors.append(
                        f"fragments: CONFIG_{sym}={seen[sym][1]} in "
                        f"{seen[sym][0]} vs ={val} in {frag.name}")
                seen.setdefault(sym, (frag.name, val))
                if sym in cfg and cfg[sym] != val:
                    msg = (f"fragment {frag.name}: CONFIG_{sym}={val}"
                           f" vs defconfig ={cfg[sym]}")
                    if sym in HARD_OFF or \
                            sym.startswith(FAMILY_PREFIXES):
                        errors.append(msg + " (power actuation)")
                    else:
                        warnings.append(msg + (" [known non-power]"
                                         if sym in KNOWN_WARN else
                                         " [unclassified]"))
    for w in warnings:
        print(f"WARN: {w}")
    if errors:
        for e in errors:
            print(f"FAIL: {e}", file=sys.stderr)
        print(f"FAIL: {len(errors)} error(s), {len(warnings)} warn(s)")
        return 1
    print(f"PASS: defconfig power fail-closed "
          f"({len(cfg)} symbols, {len(warnings)} warn(s))")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
