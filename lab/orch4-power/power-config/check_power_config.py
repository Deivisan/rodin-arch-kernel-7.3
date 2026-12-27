#!/usr/bin/env python3
"""Checker fail-closed power/thermal/charger rodin 7.3 (NAO-FLASHABLE).

Sem --audit: valida o efetivo (rodin_defconfig + fragmento corrigido)
e o DTS charger/thermal; qualquer violacao/arquivo ausente = exit != 0.
Com --audit: relata os achados do estado atual (defconfig+frags) sem
falhar por eles; falha so em erro de leitura/parse (exit 2).
Nao compila, nao toca HW, nao escreve fora de stdout.
"""
import argparse
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]  # raiz do repo
DEF = ROOT / "arch/arm64/configs"
DTS = ROOT / "arch/arm64/boot/dts/mediatek"
FRAG = HERE / "rodin-73-power-thermal.config"

# Atuacao de carga/rail/TCPC ou PMIC errado: nunca y/m no efetivo.
FORBIDDEN = {
    "CHARGER_BQ25980", "CHARGER_BQ25890", "CHARGER_MT6360",
    "CHARGER_RK817", "CHARGER_BQ25985", "CHARGER_SC858X",
    "MFD_MT6375", "CHARGER_MT6375", "TYPEC_MT6375", "MFD_MT6685",
    "MFD_MT6368", "REGULATOR_MT6368", "MFD_MT6360", "MFD_MT6397",
    "REGULATOR_MT6315", "REGULATOR_MT6357", "REGULATOR_MT6358",
    "REGULATOR_MT6359", "REGULATOR_MT6360", "REGULATOR_MT6397",
    "KEYBOARD_MTK_PMIC", "RTC_DRV_MT6397", "MTK_PMIC_WRAP",
    "TYPEC_TCPM", "TYPEC_TCPCI", "TYPEC_UCSI", "TYPEC_MT6360",
    "THERMAL_EMULATION", "THERMAL_GOV_POWER_ALLOCATOR",
    "THERMAL_GOV_USER_SPACE", "MTK_THERMAL", "GENERIC_ADC_THERMAL",
    "HIBERNATION", "PM_USERSPACE_AUTOSLEEP", "PM_WAKELOCKS",
    "PM_DEBUG", "PM_ADVANCED_DEBUG", "POWERCAP", "DTPM",
    "ARM_MEDIATEK_CPUFREQ", "CPUFREQ_DT", "ARM_SCPI_CPUFREQ",
    "ARM_SCMI_CPUFREQ", "BATTERY_SBS", "BATTERY_MAX17042",
    "BATTERY_BQ27XXX_HDQ", "POWER_RESET_GPIO", "POWER_RESET_XGENE",
    "POWER_RESET_SYSCON_POWEROFF", "SYSCON_REBOOT_MODE",
    "REGULATOR_AXP20X", "REGULATOR_BD718XX", "REGULATOR_CROS_EC",
    "REGULATOR_FAN53555", "REGULATOR_HI6421V530",
    "REGULATOR_MAX77620", "REGULATOR_MAX8973", "REGULATOR_MP8859",
    "REGULATOR_PCA9450", "REGULATOR_PFUZE100", "REGULATOR_QCOM_SPMI",
    "REGULATOR_RK808", "REGULATOR_S2MPS11", "REGULATOR_TPS65219",
    "ARM_SP805_WATCHDOG", "ARM_SBSA_WATCHDOG", "DW_WATCHDOG",
    "ARM_SMC_WATCHDOG", "EXTCON_USB_GPIO", "EXTCON_USBC_CROS_EC",
    "TYPEC_RT1711H", "TYPEC_FUSB302", "TYPEC_TPS6598X",
}
REQUIRED = {
    "PM": "y", "SUSPEND": "y", "POWER_SUPPLY": "y", "THERMAL": "y",
    "THERMAL_OF": "y", "REGULATOR": "y", "HWMON": "y",
    "BATTERY_BQ27XXX": "m", "BATTERY_BQ27XXX_I2C": "m",
    "MTK_LVTS_THERMAL": "m", "CPU_THERMAL": "m",
    "DEVFREQ_THERMAL": "m", "CPU_FREQ_GOV_SCHEDUTIL": "y",
    "PM_OPP": "y", "ARM_MEDIATEK_CPUFREQ_HW": "m",
    "PM_GENERIC_DOMAINS": "y", "MTK_SCPSYS_PM_DOMAINS": "y",
    "SPMI": "y", "SPMI_MTK_PMIF": "m", "TYPEC": "m",
    "MEDIATEK_WATCHDOG": "y", "REGULATOR_FIXED_VOLTAGE": "y",
}
# Mortos no defconfig atual: =y/m sem no DTS nem match mt6899.
DEAD_Y = ["MFD_MT6360", "MFD_MT6397", "REGULATOR_MT6357",
          "REGULATOR_MT6358", "REGULATOR_MT6359", "REGULATOR_MT6360",
          "REGULATOR_MT6397", "TYPEC_TCPM", "TYPEC_TCPCI",
          "TYPEC_UCSI", "CPUFREQ_DT", "ARM_MEDIATEK_CPUFREQ",
          "THERMAL_EMULATION", "HIBERNATION", "PM_USERSPACE_AUTOSLEEP"]
MISSING = ["POWER_SUPPLY", "THERMAL", "PM", "SUSPEND", "REGULATOR",
           "BATTERY_BQ27XXX_I2C", "CPU_FREQ_GOV_SCHEDUTIL", "PM_OPP",
           "ARM_MEDIATEK_CPUFREQ_HW", "MTK_SCPSYS_PM_DOMAINS",
           "PM_GENERIC_DOMAINS"]


def parse(path):
    """{sym: (valor, linha)}; erro de formato/ausencia levanta."""
    out = {}
    for i, ln0 in enumerate(path.read_text().splitlines(), 1):
        ln = ln0.strip()  # espaco em volta nao esconde simbolo
        m = re.match(r"CONFIG_([A-Za-z0-9_]+)=(.+)$", ln)
        n = re.match(r"# CONFIG_([A-Za-z0-9_]+) is not set$", ln)
        if m and not re.fullmatch(r'[ymn]|"[^"]*"|0x[0-9a-fA-F]+|-?\d+',
                                  m.group(2).strip()):
            raise ValueError(f"{path.name}:{i}: valor malformado: {ln0!r}")
        if m:
            sym, val = m.group(1), m.group(2)
        elif n:
            sym, val = n.group(1), "n"
        elif ln.startswith("CONFIG_") or ln.startswith("# CONFIG_"):
            raise ValueError(f"{path.name}:{i}: linha malformada: {ln!r}")
        else:
            continue
        if sym in out:
            raise ValueError(f"{path.name}:{i}: simbolo duplicado {sym}")
        out[sym] = (val, i)
    return out


def audit(defc, frags):
    """Achados do estado atual; lista de strings, sem efeito colateral."""
    f = []
    for sym in sorted(FORBIDDEN):
        if defc.get(sym, ("n", 0))[0] in ("y", "m"):
            f.append(f"PERIGOSO defconfig {sym}={defc[sym][0]} "
                     f"(linha {defc[sym][1]})")
    for sym in DEAD_Y:
        if defc.get(sym, ("n", 0))[0] == "y":
            f.append(f"MORTO-Y defconfig {sym}=y sem no/match mt6899")
    for sym in MISSING:
        if sym not in defc:
            f.append(f"FALTANTE defconfig sem {sym} explicito")
    if defc.get("BATTERY_BQ27XXX", ("", 0))[0] == "y" and \
            "BATTERY_BQ27XXX_I2C" not in defc:
        f.append("MORTO BATTERY_BQ27XXX=y sem _I2C: gauge nunca binda")
    if defc.get("HWMON", ("", 0))[0] == "n":
        f.append("HWMON=n com MTK_LVTS_THERMAL=m: verificar depends "
                 "na arvore pinada (risco de simbolo caido)")
    for name, fd in frags.items():
        for sym, (val, ln) in sorted(fd.items()):
            if sym in defc and defc[sym][0] != val:
                f.append(f"CONFLITO {name}:{ln} {sym}={val} vs "
                         f"defconfig={defc[sym][0]}")
    return f


def check(defc, frag, dts_charger, dts_soc, frags=None):
    """Violacoes do efetivo corrigido + DTS; vazio = PASS."""
    eff = dict(defc)
    eff.update(frag)
    v = []
    for sym in sorted(FORBIDDEN):
        if eff.get(sym, ("n", 0))[0] in ("y", "m"):
            v.append(f"FORBIDDEN {sym}={eff[sym][0]} no efetivo")
    # Outro fragmento ligando forbidden e fail-open mesmo se este
    # fragmento desliga depois (ordem de merge nao e garantia).
    for name, fd in sorted((frags or {}).items()):
        for sym in sorted(FORBIDDEN):
            if fd.get(sym, ("n", 0))[0] in ("y", "m"):
                v.append(f"FORBIDDEN {sym}={fd[sym][0]} em {name}")
    for sym, want in sorted(REQUIRED.items()):
        got = eff.get(sym, ("ausente", 0))[0]
        if got != want:
            v.append(f"REQUIRED {sym} esperado {want}, efetivo {got}")
        if sym not in frag:
            v.append(f"REQUIRED {sym} nao explicito no fragmento")
    for name, text in (("charger-battery.dtsi", dts_charger),
                       ("mt6899.dtsi", dts_soc)):
        if 'status = "okay"' in text and name == "charger-battery.dtsi":
            v.append(f"DTS {name} com status okay (carga fail-open)")
    if "mediatek,mt6899-lvts" not in dts_soc:
        v.append("DTS lvts sumiu: thermal-zones orfas")
    if "thermal-zones" not in dts_soc:
        v.append("DTS sem thermal-zones")
    return v


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--audit", action="store_true")
    ap.add_argument("--defconfig", type=pathlib.Path,
                    default=DEF / "rodin_defconfig")
    ap.add_argument("--fragment", type=pathlib.Path, default=FRAG)
    ap.add_argument("--dts-charger", type=pathlib.Path,
                    default=DTS / "mt6899-charger-battery.dtsi")
    ap.add_argument("--dts-soc", type=pathlib.Path,
                    default=DTS / "mt6899.dtsi")
    a = ap.parse_args(argv)
    try:
        defc = parse(a.defconfig)
        frag = parse(a.fragment)
        dts_c = a.dts_charger.read_text()
        dts_s = a.dts_soc.read_text()
        frags = {p.name: parse(p) for p in
                 sorted(a.defconfig.parent.glob("*.config"))}
    except (OSError, ValueError) as e:
        print(f"FAIL-CLOSED: {e}", file=sys.stderr)
        return 2
    findings = audit(defc, frags)
    print(f"audit: {len(findings)} achados no estado atual")
    for x in findings:
        print(f"  {x}")
    if a.audit:
        return 0
    viol = check(defc, frag, dts_c, dts_s, frags)
    if viol:
        for x in viol:
            print(f"FAIL {x}", file=sys.stderr)
        return 1
    print(f"PASS efetivo corrigido: {len(REQUIRED)} required, "
          f"{len(FORBIDDEN)} forbidden fora, DTS disabled")
    return 0


if __name__ == "__main__":
    sys.exit(main())
