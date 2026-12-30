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
# Lane1795: sem provider DDR/EMI/CCI devfreq nem no DTS (HW=0),
# governor devfreq built-in e atuacao orfa (PERFORMANCE=max freq);
# so SIMPLE_ONDEMAND sobrevive, via select de LIMA/PANFROST=m com
# no GPU disabled -- select nao se pinna com 'is not set'. Os 4
# simbolos lane1795 estao no HARD_OFF abaixo (sem comentario dentro
# da string: .split() viraria simbolo).
HARD_OFF = frozenset("""
THERMAL_EMULATION THERMAL_GOV_USER_SPACE THERMAL_GOV_BANG_BANG
THERMAL_GOV_POWER_ALLOCATOR CPU_THERMAL
CPU_IDLE_THERMAL DEVFREQ_THERMAL CPU_FREQ_GOV_USERSPACE
DEVFREQ_GOV_USERSPACE ARM_MEDIATEK_CCI_DEVFREQ PM_USERSPACE_AUTOSLEEP
DEVFREQ_GOV_PERFORMANCE DEVFREQ_GOV_POWERSAVE DEVFREQ_GOV_PASSIVE
PM_DEVFREQ_EVENT
ARM_EXYNOS_BUS_DEVFREQ ARM_HISI_UNCORE_DEVFREQ ARM_IMX_BUS_DEVFREQ ARM_IMX8M_DDRC_DEVFREQ ARM_TEGRA_DEVFREQ
ARM_RK3399_DMC_DEVFREQ ARM_SUN8I_A33_MBUS_DEVFREQ DEVFREQ_EVENT_EXYNOS_NOCP DEVFREQ_EVENT_EXYNOS_PPMU DEVFREQ_EVENT_ROCKCHIP_DFI
PM_WAKELOCKS HIBERNATION SUSPEND PM_SLEEP PM_AUTOSLEEP POWERCAP
IDLE_INJECT DTPM DTPM_CPU
DTPM_DEVFREQ BATTERY_SBS BATTERY_MAX17042 BATTERY_MAX17040
BATTERY_BQ27XXX_HDQ BATTERY_CW2015 BATTERY_DS2780 CPUFREQ_DT
CHARGER_MANAGER BATTERY_MT6899_CHARGER
CPUFREQ_DT_PLATDEV ARM_SCPI_CPUFREQ ARM_MEDIATEK_CPUFREQ
ARM_SCMI_CPUFREQ ACPI_CPPC_CPUFREQ REMOTEPROC REMOTEPROC_CDEV
MTK_SCP RPMSG_CHAR RPMSG_CTRL PSTORE PSTORE_CONSOLE
PSTORE_FTRACE PSTORE_PMSG PSTORE_RAM BT CFG80211 MAC80211 MAC80211_LEDS SYSCON_REBOOT_MODE
NVMEM_REBOOT_MODE SPMI SPMI_MTK_PMIF MTK_PMIC_WRAP MTK_SVS
KEYBOARD_MTK_PMIC TYPEC_MT6360 MFD_MT6375_RODIN RTC_DRV_MT6397 ARM_SCMI_PROTOCOL
ARM_SCMI_TRANSPORT_VIRTIO ARM_SCPI_PROTOCOL COMMON_CLK_SCMI
COMMON_CLK_SCPI CMA_DEBUGFS DMABUF_HEAPS_CMA
TOUCHSCREEN_GOODIX USB_DWC3 USB_DWC2 I2C_CHARDEV SPI_SPIDEV UIO
VFIO VFIO_PCI KEYBOARD_ADC IIO NVMEM MTK_THERMAL MTK_LVTS_THERMAL
NVMEM_LAYOUT_SL28_VPD NVMEM_RMEM EEPROM_AT24 EEPROM_AT25
POWER_RESET_QCOM_PON POWER_RESET_MT6323 MFD_ROHM_BD718XX MFD_MAX77620
REGULATOR_AXP20X REGULATOR_BD718XX REGULATOR_BD9571MWV
REGULATOR_CROS_EC REGULATOR_DA9211 REGULATOR_FAN53555
REGULATOR_FIXED_VOLTAGE REGULATOR_GPIO REGULATOR_HI6421V530
REGULATOR_LP873X REGULATOR_MAX20411 REGULATOR_MAX77620
REGULATOR_MAX8973 REGULATOR_MP8859 REGULATOR_MT6315
REGULATOR_MT6357 REGULATOR_MT6358 REGULATOR_MT6359
REGULATOR_MT6360 REGULATOR_MT6397 REGULATOR_PCA9450
REGULATOR_PF8X00 REGULATOR_PFUZE100 REGULATOR_PWM
REGULATOR_QCOM_PM8008 REGULATOR_QCOM_SPMI
REGULATOR_QCOM_USB_VBUS REGULATOR_RAA215300 REGULATOR_RK808
REGULATOR_S2MPS11 REGULATOR_TPS65132 REGULATOR_TPS65219
REGULATOR_VCTRL
COMMON_CLK_CS2000_CP COMMON_CLK_RS9_PCIE
COMMON_CLK_VC3 COMMON_CLK_VC5 COMMON_CLK_XLNX_CLKWZRD
POWER_RESET_AS3722 POWER_RESET_AT91_POWEROFF POWER_RESET_AT91_RESET
POWER_RESET_AT91_SAMA5D2_SHDWC POWER_RESET_ATC260X POWER_RESET_AXXIA
POWER_RESET_BRCMKONA POWER_RESET_BRCMSTB POWER_RESET_EP93XX
POWER_RESET_GEMINI_POWEROFF POWER_RESET_HISI POWER_RESET_LINKSTATION
POWER_RESET_MCF_RCM POWER_RESET_MACSMC POWER_RESET_MSM
POWER_RESET_OCELOT_RESET POWER_RESET_ODROID_GO_ULTRA_POWEROFF
POWER_RESET_PIIX4_POWEROFF POWER_RESET_LTC2952 POWER_RESET_QNAP
POWER_RESET_REGULATOR POWER_RESET_RESTART POWER_RESET_ST
POWER_RESET_TH1520_AON POWER_RESET_TORADEX_EC POWER_RESET_TPS65086
POWER_RESET_VERSATILE POWER_RESET_VEXPRESS POWER_RESET_KEYSTONE
POWER_RESET_SPACEMIT_P1 POWER_RESET_RMOBILE POWER_RESET_SC27XX
POWER_MLXBF POWER_RESET_QEMU_VIRT_CTRL POWER_RESET_GPIO
POWER_RESET_GPIO_RESTART POWER_RESET_XGENE POWER_RESET_SYSCON
POWER_RESET_SYSCON_POWEROFF
WATCHDOG_NOWAYOUT WATCHDOG_HANDLE_BOOT_ENABLED
ARM_SBSA_WATCHDOG ARM_SMC_WATCHDOG ARM_SP805_WATCHDOG DW_WATCHDOG
XILINX_WATCHDOG XILINX_WINDOW_WATCHDOG
MFD_ACT8945A MFD_ADP5585 MFD_AXP20X_I2C MFD_BD9571MWV MFD_DA9062
MFD_HI6421_PMIC MFD_MAX77620 MFD_MAX77759 MFD_MT6360 MFD_MT6397
MFD_MT6685 MFD_QCOM_PM8008 MFD_RK8XX_I2C MFD_RK8XX_SPI
MFD_ROHM_BD718XX MFD_SEC_I2C MFD_TI_LP873X MFD_TPS65219
MFD_TPS6594_I2C MFD_WCD934X
PCIE_DW_PLAT_EP
TCG_TPM TCG_TIS TCG_TIS_SPI TCG_TIS_SPI_CR50 TCG_TIS_I2C_CR50
TCG_TIS_I2C_INFINEON
HW_RANDOM_HISI_TRNG HW_RANDOM_CCTRNG CRYPTO_DEV_CCREE
CRYPTO_DEV_HISI_SEC2 CRYPTO_DEV_HISI_ZIP CRYPTO_DEV_HISI_HPRE
THERMAL_STATISTICS GENERIC_ADC_THERMAL MTK_MT6899_LVTS_THERMAL
THERMAL_GOV_FAIR_SHARE
THERMAL_DEFAULT_GOV_FAIR_SHARE THERMAL_DEFAULT_GOV_USER_SPACE
THERMAL_DEFAULT_GOV_POWER_ALLOCATOR THERMAL_DEFAULT_GOV_BANG_BANG
CPU_FREQ_DEFAULT_GOV_PERFORMANCE CPU_FREQ_DEFAULT_GOV_POWERSAVE
CPU_FREQ_DEFAULT_GOV_USERSPACE CPU_FREQ_DEFAULT_GOV_ONDEMAND
CPU_FREQ_DEFAULT_GOV_CONSERVATIVE
""".split())
# Lane0416: a choice *_DEFAULT_GOV_* faz select do governor, mas
# nao casava com a familia THERMAL_GOV_* nem estava em HARD_OFF/
# REQUIRED: THERMAL_DEFAULT_GOV_BANG_BANG=y (select ressuscita o
# governor pinado off) passava so com WARN de fragmento, e apagar
# CPU_FREQ_DEFAULT_GOV_SCHEDUTIL=y deixava o default da choice
# decidir. Alternativas pinadas off acima; defaults canonicos
# (schedutil/step_wise) exigidos em REQUIRED abaixo.
# Lane1911: pins acima sao espelho dos outros dois checkers
# (watchdog-rtc HARD_OFF, fonte-unica OFF). Sem espelho aqui, apagar
# o pin estrangeiro/nowayout do defconfig passava nos tres.

# MFD estrangeiros (lane1838): pin explicito obrigatorio no
# defconfig e espelho completo em fragmento que os cite. Apagar o
# pin nao pode passar (ausencia = default/select decide). Fora da
# lista: MFD_MT6685 (lane propria, pin ja no defconfig) e o
# esqueleto local MFD_MT6375_RODIN (so =m, ver MODULE_ONLY).
FOREIGN_MFD_OFF = frozenset("""
MFD_ACT8945A MFD_ADP5585 MFD_AXP20X_I2C MFD_BD9571MWV MFD_DA9062
MFD_HI6421_PMIC MFD_MAX77620 MFD_MAX77759 MFD_MT6360 MFD_MT6397
MFD_QCOM_PM8008 MFD_RK8XX_I2C MFD_RK8XX_SPI MFD_ROHM_BD718XX
MFD_SEC_I2C MFD_TI_LP873X MFD_TPS65219 MFD_TPS6594_I2C MFD_WCD934X
""".split())
HARD_OFF = HARD_OFF | FOREIGN_MFD_OFF

# Families: any member =y/=m is FAIL, including symbols added later
# (a new CHARGER_*/BATTERY_*/POWER_SUPPLY_*/REGULATOR_*/MFD_*/BT_*
# part is actuation until a provider is proven; BATTERY_*/gauge and
# POWER_SUPPLY_* were missing, so a foreign fuel-gauge such as
# BATTERY_CW2015=y passed this checker). Explicit-off lines for
# known members are required by HARD_OFF / the purge fragment, not
# for every future member, so family members may be absent.
# Only rodin power-supply members allowed on: read-only BQ27XXX
# gauge pair (=m+=m, enforced below) and MT6375 skeleton (=m only,
# probe -ENODEV; MODULE_ONLY below). Everything else foreign FAILs.
# (a new CHARGER_*/BATTERY_*/REGULATOR_*/MFD_*/BT_* part is
# actuation until a provider is proven; lane1915: BATTERY_* was
# missing, so foreign gauges -- DS2780/MAX17040/CW2015 and the
# wrong-transport BQ27XXX_HDQ -- passed while CHARGER_* failed).
# Explicit-off lines for known members are required by HARD_OFF /
# the purge fragment, not for every future member, so family
# members may be absent. Only exceptions, exact and =m-only
# (enforced below): the read-only BQ27XXX gauge pair and the
# MT6375 charger-MFD skeleton whose probe refuses -ENODEV before
# any I2C (fonte-unica canon; without this the checker rejected
# the real charger-battery fragment and sat orphan/red).
FAMILY_PREFIXES = ("CHARGER_", "BATTERY_", "POWER_SUPPLY_",
                   "REGULATOR_", "MFD_", "BT_", "POWER_RESET_",
                   "THERMAL_GOV_", "PSTORE_", "REMOTEPROC_", "TCG_", "NVMEM_", "EEPROM_")
FAMILY_OK = frozenset({"BATTERY_BQ27XXX", "BATTERY_BQ27XXX_I2C",
                       "MFD_MT6375_RODIN"})
# (a new CHARGER_*/REGULATOR_*/MFD_*/BT_* part is actuation until a
# provider is proven). Explicit-off lines for known members are
# required by HARD_OFF / the purge fragment, not for every future
# member, so family members may be absent.
# Foreign watchdogs: only the MediaTek one is the rodin provider.
# Passive thermal reporting only (no cooler registered, HW=0):
# step_wise governor + netlink cannot actuate without cooling device.
THERMAL_PASSIVE_OK = frozenset({"THERMAL_GOV_STEP_WISE", "THERMAL_NETLINK"})
WATCHDOG_OK = frozenset({"WATCHDOG", "MEDIATEK_WATCHDOG",
                         "WQ_WATCHDOG"})
# Lane1921: conjunto cpuidle exato (espelho fonte-unica canon e
# watchdog-rtc; checker orfao nao tinha familia CPU_IDLE_* nenhuma:
# estrangeiro =y e apagar GOV/PSCI passavam). Pin fora do conjunto,
# com qualquer valor, e decisao sem espelho: FAIL. Sem flip do
# canon ON (lane1793/HW decide); ausencia de estrangeiro nao afirma
# valor efetivo (select/default do Kconfig).
CPUIDLE_ON = frozenset()  # canon l1933: cpuidle OFF (122)
CPUIDLE_OFF = frozenset({"CPU_IDLE", "CPU_IDLE_GOV_MENU", "CPU_IDLE_GOV_TEO", "ARM_PSCI_CPUIDLE", "CPU_IDLE_THERMAL", "IDLE_INJECT"})
FAILCLOSED_NAME = "rodin-73-power-failclosed.config"


def is_cpuidle(sym):
    return sym == "CPU_IDLE" or sym.startswith(
        ("CPU_IDLE_", "DT_IDLE_")) or sym in (
        "ARM_PSCI_CPUIDLE", "ARM_PSCI_CPUIDLE_DOMAIN",
        "HALTPOLL_CPUIDLE", "IDLE_INJECT")
# Local (non-vanilla) symbols: module-only if present, never =y.
MODULE_ONLY = frozenset("""
ARM_MEDIATEK_CPUFREQ_HW MTK_SCP_MT6899 LEDS_AW21024 MFD_MT6375_RODIN
TOUCHSCREEN_FOCALTECH_FT3683G MTK_CONNSYS_MT6899
ARM_MEDIATEK_CPUFREQ_HW MTK_SCP_MT6899 LEDS_AW21024
TOUCHSCREEN_FOCALTECH_FT3683G MTK_CONNSYS_MT6899 MFD_MT6375_RODIN
DRM_MEDIATEK_DSI_MT6899 PHY_MTK_MIPI_DPHY_MT6899
MFD_MT6375_RODIN
""".split())
REQUIRED = {
    "ARCH_MEDIATEK": "y", "MEDIATEK_WATCHDOG": "n", "WATCHDOG": "n",  # lane08: watchdog OFF fail-closed
    "COMMON_CLK_MT6899": "y", "PINCTRL_MT6899": "y",
    "CPU_FREQ": "y", "CPU_FREQ_GOV_SCHEDUTIL": "y",
    "CPU_FREQ_DEFAULT_GOV_SCHEDUTIL": "y",  # lane0416
    # Lane1921: canon cpuidle ON explicito (apagar passava aqui).
    "CPU_IDLE_GOV_MENU": "n", "CPU_IDLE_GOV_TEO": "n",
    "ARM_PSCI_CPUIDLE": "n",
    # Read-only gauge, fragment charger-battery: core+transport as
    # modules. Core =y without _I2C (old defconfig) probes nothing
    # useful and hides the missing transport; _I2C alone is orphan.
    "BATTERY_BQ27XXX": "m", "BATTERY_BQ27XXX_I2C": "m",
    "TOUCHSCREEN_GOODIX_BERLIN_SPI": "m",
    # Lane21 orfaos: pai THERMAL explicito (passivo, fragmento
    # cpufreq-cooling); LVTS off (sob if MTK_THERMAL, off);
    # IIO/NVMEM off (HARD_OFF).
    "THERMAL": "y", "THERMAL_DEFAULT_GOV_STEP_WISE": "y",  # lane0416
}
# Parent off => child =y/=m is an orphan Kconfig would silently
# drop (or worse, resurrect via select): FAIL, do not rely on drop.
ORPHAN_CHILDREN = {
    "BT": ("BT_",), "MAC80211": ("MAC80211_",), "DTPM": ("DTPM_",),
    "REMOTEPROC": ("REMOTEPROC_",), "CPUFREQ_DT": ("CPUFREQ_DT_",),
    "TCG_TPM": ("TCG_",),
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


def check_foreign_mfd_mirror(cfg, label, errors):
    """Fragmento que cita MFD estrangeiro cita todos os 19: espelho
    parcial (pin apagado so no fragmento) e FAIL."""
    cited = FOREIGN_MFD_OFF & cfg.keys()
    if cited and cited != FOREIGN_MFD_OFF:
        for sym in sorted(FOREIGN_MFD_OFF - cited):
            errors.append(f"{label}: CONFIG_{sym} absent, fragment "
                          "cites foreign MFD but mirror is partial")


def check_cfg(cfg, label, errors, require_explicit_off):
    for sym in sorted(HARD_OFF):
        val = cfg.get(sym)
        if (sym, val) in (("MFD_MT6375_RODIN", "m"),
                          ("DEVFREQ_GOV_PASSIVE", "y"),
                          ("PM_DEVFREQ_EVENT", "y")):
            continue  # canon fonte-unica/compile-proof (integrador)
        if val in ("y", "m"):
            errors.append(f"{label}: CONFIG_{sym}={val} actuation "
                          "without provider/proof (HW=0)")
        elif val is not None and val != "n":
            # Lane0390: pin HARD_OFF so aceita 'is not set' (ou as
            # excecoes canon acima); =1/="y"/hex apagava o pin e
            # passava, pois parse() aceita int/string genericos.
            # Idem SUSPEND/PM_SLEEP/PM_AUTOSLEEP, ja pinados n no
            # defconfig e no fragmento failclosed mas fora daqui:
            # =y no defconfig passava e em fragmento so virava WARN.
            errors.append(f"{label}: CONFIG_{sym}={val} want "
                          "explicit 'is not set' (HW=0)")
        elif val is None and require_explicit_off:
            errors.append(f"{label}: CONFIG_{sym} absent, want "
                          "explicit 'is not set'")
    for sym, val in sorted(cfg.items()):
        # Lane1911: WATCHDOG_* numerico (OPEN_TIMEOUT) tambem e pin
        # orfao sob WATCHDOG=n, nao so =y/=m.
        if sym.startswith("WATCHDOG_") and val != "n":
            errors.append(f"{label}: CONFIG_{sym}={val} watchdog "
                          "option set, WATCHDOG is off (HW=0)")
        # Lane1921: cpuidle estrangeiro com qualquer valor, e canon
        # ON/OFF com valor errado, mesmo em fragmento parcial.
        if is_cpuidle(sym):
            if sym not in CPUIDLE_ON | CPUIDLE_OFF:
                errors.append(
                    f"{label}: CONFIG_{sym}={val} cpuidle "
                    "estrangeiro sem espelho no canon (lane1921)")
            elif sym in CPUIDLE_ON and val != "y":
                errors.append(f"{label}: CONFIG_{sym}={val} "
                              "want =y [cpuidle canon lane1921]")
            elif sym in CPUIDLE_OFF and val != "n":
                errors.append(f"{label}: CONFIG_{sym}={val} "
                              "want =n [cpuidle canon lane1921]")
        if val not in ("y", "m"):
            continue
        # Familia purgada (1902/1914/1915/1924): so FAMILY_OK =m
        # (BQ27XXX read-only + MT6375 esqueleto) e passive thermal.
        if sym.startswith(FAMILY_PREFIXES) and \
                sym not in THERMAL_PASSIVE_OK and \
                sym not in FAMILY_OK:
            errors.append(f"{label}: CONFIG_{sym}={val} in purged "
                          "family (charger/battery/power-supply/"
                          "regulator/mfd/bt/power-reset/thermal-"
                          "gov/pstore/remoteproc/tcg)")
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
        # seed-off.config e seed integral, nao fragmento: inclui-lo
        # reprova por conflito alheio e manteve o checker orfao.
        frags = [p for p in sorted(frag_dir.glob("*.config"))
                 if p.name != "seed-off.config"]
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
            check_foreign_mfd_mirror(fcfg, frag.name, errors)
            # Lane1921: failclosed merge-last espelha pins cpuidle
            # off; apagar so dele passava nos tres espelhos.
            if frag.name == FAILCLOSED_NAME:
                for sym in sorted(CPUIDLE_OFF):
                    if fcfg.get(sym) != "n":
                        errors.append(
                            f"{frag.name}: CONFIG_{sym}="
                            f"{fcfg.get(sym, 'ABSENT')} want =n "
                            "[cpuidle canon lane1921]")
            for sym, val in sorted(fcfg.items()):
                if sym in seen and seen[sym][1] != val:
                    errors.append(
                        f"fragments: CONFIG_{sym}={seen[sym][1]} in "
                        f"{seen[sym][0]} vs ={val} in {frag.name}")
                seen.setdefault(sym, (frag.name, val))
                if sym in cfg and cfg[sym] != val:
                    msg = (f"fragment {frag.name}: CONFIG_{sym}={val}"
                           f" vs defconfig ={cfg[sym]}")
                    # REQUIRED/LOCALVERSION pins (ex.: WATCHDOG=n,
                    # fora de HARD_OFF/familia) tambem sao
                    # fail-closed: fragmento divergente ressuscitaria
                    # o pin no merge e so virava WARN (mutante
                    # CONFIG_WATCHDOG=y em fragmento passava).
                    if sym in HARD_OFF or sym in REQUIRED or \
                            sym == "LOCALVERSION" or \
                            is_cpuidle(sym) or \
                            sym.startswith(FAMILY_PREFIXES):
                        errors.append(msg + " (power actuation)")
                    elif cfg[sym] == "n" and val in ("y", "m") and \
                            sym not in KNOWN_WARN:
                        # Lane0439: pin off no defconfig mas fora de
                        # HARD_OFF/familia (ex.: PWM_MEDIATEK) era
                        # ressuscitado por fragmento so com WARN
                        # [unclassified] e PASS -- o merge fundiria
                        # o =y igual ao caso WATCHDOG acima. Pin off
                        # e decisao: religar exige classificar o
                        # simbolo (HARD_OFF/KNOWN_WARN) no mesmo
                        # commit, nunca WARN. Downgrade y->n/m segue
                        # WARN (nao ressuscita atuacao).
                        errors.append(msg + " (pin off ressuscitado "
                                      "sem classificacao, lane0439)")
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
