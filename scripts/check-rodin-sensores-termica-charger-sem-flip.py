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
    sens = read("drivers/iio/sensors/rodin-mt6899-sensors.c")
    if "rodin_sensors_probe_decide(enabled, false, false)" not in sens:
        errs.append("sensores: provider/clk nao mais false,false")
    for name, path in [("mt6363", "drivers/power/supply/mt6363-charger-rodin.c"),
                       ("mt6375", "drivers/mfd/mt6375-rodin.c")]:
        src = read(path)
        if not src or "return 0;" in src:
            errs.append(f"{name}: probe com return 0 ou ausente")
    for dtsi in ["arch/arm64/boot/dts/mediatek/mt6899-scp-sensorhub.dtsi",
                 "arch/arm64/boot/dts/mediatek/mt6899-sensors.dtsi"]:
        if 'status = "okay"' in read(dtsi):
            errs.append(f"{dtsi}: status okay sem HW")
    cfg = read("arch/arm64/configs/rodin-73-lvts.config") + read("arch/arm64/configs/rodin-73-scp-sensorhub.config")
    for sym in ["MTK_MT6899_LVTS_THERMAL", "MTK_SCP_MT6899", "RODIN_MT6899_SENSORS", "IIO"]:
        if re.search(rf"^CONFIG_{sym}=[ym]$", cfg, re.M):
            errs.append(f"config: CONFIG_{sym} ligado sem calibracao/HW")
        if f"# CONFIG_{sym} is not set" not in cfg:
            errs.append(f"config: pin off CONFIG_{sym} sumiu")
    for e in errs: print("FAIL", e)
    print("OK sensores-termica-charger sem flip (HW=0)" if not errs else f"{len(errs)} falhas")
    return 1 if errs else 0
if __name__ == "__main__": raise SystemExit(main())
