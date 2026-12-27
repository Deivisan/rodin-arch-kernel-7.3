#!/usr/bin/env python3
"""Fail-closed checker for the MT6375 charger skeleton (offline).

Audits, read-only:
  * worktree DTS/config (orch4-power): MT6375 subtree disabled,
    no actuation properties, no MT6375 driver enabled;
  * staging driver-data/skeleton: probe refuses -ENODEV, zero
    bus/register/power-supply/regulator actuation tokens in code
    (comments stripped), Kconfig default-off, config not set.

Exit 0 = PASS, 1 = FAIL (reasons on stderr).  No HW, no flash.
"""
import re
import sys
from pathlib import Path

STAGING = Path(__file__).resolve().parent.parent
# Repo layout: lab/orch4-power/charger-mt6375 -> raiz do repo.
WORKTREE = STAGING.parents[2]

FORBIDDEN_CODE_TOKENS = (
    "regmap_", "i2c_smbus", "i2c_master_send", "i2c_transfer",
    "power_supply_register", "power_supply_register_ws",
    "regulator_enable", "regulator_set_voltage",
    "regulator_set_current_limit", "gpiod_set", "gpio_set",
    "request_irq", "devm_request", "writel", "writeb", "writew",
    "iowrite", "pmic_write", "charger_set", "set_charging",
    "set_input_current", "set_charge_current", "otg_enable",
)


def strip_c_comments(text):
    text = re.sub(r"/\*.*?\*/", " ", text, flags=re.S)
    return re.sub(r"//[^\n]*", " ", text)


def check_driver(c_text, h_text):
    errs = []
    code = strip_c_comments(c_text) + "\n" + strip_c_comments(h_text)
    for tok in FORBIDDEN_CODE_TOKENS:
        if tok in code:
            errs.append(f"forbidden actuation token in code: {tok}")
    if "mt6375_charger_probe_guard" not in code:
        errs.append("probe guard missing")
    if code.count("return -ENODEV") < 2:
        errs.append("guard must refuse -ENODEV on gate failure AND unconditionally")
    # Exactamente false: =1/=true/qualquer outro valor e fail-open.
    for gate in ("hw_validated", "actuation_allowed"):
        vals = re.findall(rf"\.{gate}\s*=\s*([^,;}}]+)", code)
        if vals != ["false"]:
            errs.append(f"{gate} must be exactly false, got {vals}")
    if ".parent_i2c_addr = 0x34" not in code:
        errs.append("parent_i2c_addr must record DTS reservation 0x34")
    if '"mediatek,mt6375-chg"' not in code:
        errs.append("charger child compatible missing")
    if re.search(r'compatible\s*=\s*"mediatek,mt6375"', code):
        errs.append("driver must not claim the MFD parent compatible")
    if re.search(r"\breturn\s+0\s*;", strip_c_comments(c_text)):
        errs.append("probe path must never return success")
    return errs


def check_kconfig_config(kconfig_text, config_text):
    errs = []
    if "config CHARGER_MT6375" not in kconfig_text:
        errs.append("CHARGER_MT6375 Kconfig missing")
    if re.search(r"^\s*default\s+[ym]\b", kconfig_text, flags=re.M):
        errs.append("CHARGER_MT6375 must default off")
    if re.search(r"^CONFIG_CHARGER_MT6375=[ym]", config_text, flags=re.M):
        errs.append("config fragment must not enable CHARGER_MT6375")
    if "# CONFIG_CHARGER_MT6375 is not set" not in config_text:
        errs.append("config fragment must state not-set explicitly")
    return errs


def _node_block(text, label):
    m = re.search(rf"\b{label}\s*:\s*[^{{]*\{{(.*?)\n\t\}};", text, flags=re.S)
    return m.group(1) if m else None


def check_worktree_dts(dtsi_text, rodin_text, i2c_text, cfg_text):
    errs = []
    if 'compatible = "mediatek,mt6375";' not in dtsi_text:
        errs.append("DTS parent compatible mediatek,mt6375 missing")
    if "reg = <0x34>;" not in dtsi_text:
        errs.append("DTS parent reg <0x34> missing")
    for label, compat in (("mt6375_chg", "mediatek,mt6375-chg"),
                          ("mt6375_gauge", "mediatek,mt6375-gauge")):
        if f'compatible = "{compat}";' not in dtsi_text:
            errs.append(f"DTS {compat} missing")
    # Every status in the charger fragment must be disabled.
    statuses = re.findall(r'status\s*=\s*"([^"]+)"', dtsi_text)
    if not statuses or any(s != "disabled" for s in statuses):
        errs.append(f"charger dtsi statuses must all be disabled: {statuses}")
    # No actuation/policy properties anywhere in the fragment.
    for prop in ("interrupts", "supplies", "charger,", "pd_cp_manager",
                 "lk_charger", "constant-charge", "input-current",
                 "termination-current", "monitored-battery"):
        # 'interrupts'/'supplies' etc. may appear in the header
        # comment as deliberately-omitted; check assignments only.
        if re.search(rf"^\s*{re.escape(prop)}[\w-]*\s*=", dtsi_text, flags=re.M):
            errs.append(f"charger dtsi must not assign property: {prop}")
    # Board DTS re-asserts disabled; TODOS os overrides contam (o
    # ultimo vence no DTS: override posterior okay e fail-open).
    for label in ("mt6375", "mt6375_chg", "mt6375_gauge"):
        blocks = re.findall(rf"&{label}\s*\{{(.*?)\}};", rodin_text, re.S)
        sts = [s for b in blocks
               for s in re.findall(r'status\s*=\s*"([^"]+)"', b)]
        if not sts or any(s != "disabled" for s in sts):
            errs.append(f"rodin.dts &{label} overrides must all be "
                        f"disabled: {sts}")
    # Parent bus i2c5 disabled.
    m = re.search(r"i2c5:\s*i2c@11f01000\s*\{(.*?)\n\t\t\};", i2c_text, flags=re.S)
    if not m or 'status = "disabled";' not in m.group(1):
        errs.append("i2c5 (0x11f01000) must stay disabled")
    if re.search(r'status\s*=\s*"okay"', dtsi_text):
        errs.append("charger dtsi must contain no status okay")
    # Existing config fragment enables no MT6375/charger driver.
    # Unica excecao: esqueleto fail-closed MFD_MT6375_RODIN=m (probe
    # -ENODEV, nos disabled). =y ou qualquer outro MT6375: FAIL.
    for sym, val in re.findall(r"^CONFIG_(\w*MT6375\w*)=([ym])",
                               cfg_text, flags=re.M):
        if (sym, val) != ("MFD_MT6375_RODIN", "m"):
            errs.append(f"worktree config enables MT6375 driver {sym}={val}")
    return errs


def main():
    base = WORKTREE / "arch/arm64"
    try:
        dtsi = (base / "boot/dts/mediatek/mt6899-charger-battery.dtsi").read_text()
        rodin = (base / "boot/dts/mediatek/mt6899-rodin.dts").read_text()
        i2c = (base / "boot/dts/mediatek/mt6899-i2c-spi.dtsi").read_text()
        cfg = (base / "configs/rodin-73-charger-battery.config").read_text()
    except OSError as exc:
        print(f"FAIL: cannot read worktree (read-only audit): {exc}", file=sys.stderr)
        return 1
    drv = STAGING / "drivers/power/supply"
    errs = []
    errs += check_worktree_dts(dtsi, rodin, i2c, cfg)
    errs += check_driver((drv / "charger-mt6375.c").read_text(),
                         (drv / "charger-mt6375.h").read_text())
    errs += check_kconfig_config(
        (drv / "Kconfig.mt6375").read_text(),
        (STAGING / "arch/arm64/configs/rodin-73-charger-mt6375.config").read_text())
    if errs:
        for e in errs:
            print(f"FAIL: {e}", file=sys.stderr)
        return 1
    print("PASS charger-mt6375 fail-closed: DTS triplo-disabled, "
          "probe -ENODEV, zero atuacao, config off")
    return 0


if __name__ == "__main__":
    sys.exit(main())
