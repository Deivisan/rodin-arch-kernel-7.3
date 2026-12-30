#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Cross-pin sensores SCP + LVTS + charger MT6363/MT6375: sem calibracao
provada nao ha flip. NAO-FLASHABLE, HW=0. Checkers por subsistema ja
existem; este fecha o flip cruzado (ligar config/DTS de um lado com o
gate do outro ainda fechado, ou vice-versa)."""
import pathlib, re, sys
ROOT = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else pathlib.Path(__file__).resolve().parents[1]
def read(p):
    f = ROOT / p
    return f.read_text(errors="replace") if f.exists() else ""
def main():
    errs = []
    lvts = read("drivers/thermal/mt6899-lvts.c")
    if "mt6899_lvts_calib_enable_gate(NULL, NULL, NULL)" not in lvts:
        errs.append("lvts: calib gate sem NULLs (calibracao inventada?)")
    # Gate calculado tem que ser imposto, nao so logado: efuse_gate
    # era o unico dos tres sem return no probe (fail-open futuro).
    for gate in ("efuse_gate", "calib_gate", "provider_gate"):
        if f"if ({gate})\n\t\treturn -ENODEV;" not in lvts:
            errs.append(f"lvts: {gate} calculado mas nao imposto no probe")
    if re.search(r"\.(hw_validated|calibration_described)\s*=\s*true", lvts):
        errs.append("lvts: hw_validated/calibration_described=true sem HW")
    if "return -ENODEV" not in lvts:
        errs.append("lvts: probe sem -ENODEV terminal")
    # Arm gate e atuacao: trip/cooling armado sem calibracao provada
    # nao e protecao termica; calculado tem que ser imposto no probe.
    if "if (arm_gate || arm_state.trip_armed ||" not in lvts:
        errs.append("lvts: arm_gate/trip_armed nao imposto no probe")
    if ".cooling_requested = false" not in lvts:
        errs.append("lvts: cooling_requested nao mais false")
    sens = read("drivers/iio/sensors/rodin-mt6899-sensors.c")
    if "rodin_sensors_probe_decide(enabled, foreign, false, false)" not in sens:
        errs.append("sensores: provider/clk nao mais false,false")
    if sens.count("foreign = !shape_ok;") != 1 or \
            "rodin_dt_shape_scan(" not in sens:
        errs.append("sensores: forma DT exata ausente/forjavel")
    for name, path in [("mt6363", "drivers/power/supply/mt6363-charger-rodin.c"),
                       ("mt6375", "drivers/mfd/mt6375-rodin.c")]:
        src = read(path)
        if not src or "return 0;" in src:
            errs.append(f"{name}: probe com return 0 ou ausente")
    # Charger MT6363: limites nao validados sao a trava; set_property/
    # registro de psy seriam atuacao de carga sem prova em HW.
    chg = read("drivers/power/supply/mt6363-charger-rodin.c")
    if ".limits_validated = 0" not in chg:
        errs.append("mt6363: limits_validated nao mais 0")
    if re.search(r"\.set_property\s*=", chg) or "power_supply_register" in chg:
        errs.append("mt6363: set_property/registro de psy sem limites provados")
    if "return -ENODATA;" not in chg:
        errs.append("mt6363: get_property sem -ENODATA (valor inventado?)")
    for dtsi in ["arch/arm64/boot/dts/mediatek/mt6899-scp-sensorhub.dtsi",
                 "arch/arm64/boot/dts/mediatek/mt6899-sensors.dtsi",
                 "arch/arm64/boot/dts/mediatek/mt6899-charger-battery.dtsi"]:
        if 'status = "okay"' in read(dtsi):
            errs.append(f"{dtsi}: status okay sem HW")
    # mt6899.dtsi tem nos okay legitimos: pin so no lvts + 29 zonas.
    soc = read("arch/arm64/boot/dts/mediatek/mt6899.dtsi")
    m = re.search(r"lvts: thermal-sensor@10315000 \{(.*?)\n\t\t\};", soc, re.S)
    if not m or 'status = "disabled";' not in m.group(1):
        errs.append("mt6899.dtsi: no lvts nao mais disabled")
    zones = soc.split("thermal-zones {", 1)[-1]
    if zones.count('status = "disabled";') != 29 or 'status = "okay"' in zones:
        errs.append("mt6899.dtsi: thermal-zones nao sao 29 disabled")
    if "cooling-maps" in zones:
        errs.append("mt6899.dtsi: cooling-maps sem cooling provado")
    cfg = (read("arch/arm64/configs/rodin-73-lvts.config")
           + read("arch/arm64/configs/rodin-73-scp-sensorhub.config")
           + read("arch/arm64/configs/rodin-73-charger-onda5.config"))
    for sym in ["MTK_MT6899_LVTS_THERMAL", "MTK_SCP_MT6899", "RODIN_MT6899_SENSORS", "IIO",
                "THERMAL_EMULATION", "THERMAL_GOV_USER_SPACE",
                "CHARGER_MANAGER", "BATTERY_MT6899_CHARGER"]:
        if re.search(rf"^CONFIG_{sym}=[ym]$", cfg, re.M):
            errs.append(f"config: CONFIG_{sym} ligado sem calibracao/HW")
        if f"# CONFIG_{sym} is not set" not in cfg:
            errs.append(f"config: pin off CONFIG_{sym} sumiu")
    for e in errs: print("FAIL", e)
    print("OK sensores-termica-charger sem flip (HW=0)" if not errs else f"{len(errs)} falhas")
    return 1 if errs else 0
if __name__ == "__main__": raise SystemExit(main())
