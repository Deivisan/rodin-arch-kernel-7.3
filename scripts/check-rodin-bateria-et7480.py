#!/usr/bin/env python3
"""Checker fail-closed bateria/fuel-gauge + ET7480 (rodin).

Valida fonte real: gate chamado no probe com estado HW medido
(ET7480/psy ausentes), escrita de carga -EPERM por construcao,
SOC so diagnostico com sanidade, nenhum compatible inventado,
nenhum flip okay, nenhuma atuacao (barramento/psy/set_property).
Uso: check-rodin-bateria-et7480.py [raiz]
"""
import pathlib
import re
import sys

ROOT = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else \
    pathlib.Path(__file__).resolve().parents[1]
GATE = "drivers/power/supply/rodin-battery-gate.h"
DRV = "drivers/power/supply/rodin-battery-diag.c"
KCFG = "drivers/power/supply/Kconfig.rodin-battery-diag"
MK = "drivers/power/supply/Makefile.rodin-battery-diag"
DOC = "docs/power/rodin-bateria-et7480-fuelgauge.md"
DTSI = "arch/arm64/boot/dts/mediatek/mt6899-charger-battery.dtsi"


def fail(msg):
    print(f"FAIL bateria-et7480: {msg}")
    sys.exit(1)


def read(rel):
    p = ROOT / rel
    if not p.is_file():
        fail(f"ausente {rel}")
    return p.read_text()


def main():
    gate, drv, kcfg, mk, doc = (read(GATE), read(DRV), read(KCFG),
                                read(MK), read(DOC))
    # Probe chama o gate com o estado medido, sem otimismo.
    for needle in ("rodin_battery_gate(&in)", ".et7480_present = 0",
                   ".fuel_gauge_psy_present = 0",
                   ".limits_validated = 0"):
        if needle not in drv:
            fail(f"probe sem {needle!r}")
    # Gate recusa sem ET7480/psy e sem limites validados.
    for needle in ("!in->et7480_present", "!in->fuel_gauge_psy_present",
                   "!in->limits_validated", "-RODIN_BAT_ENODEV",
                   "-RODIN_BAT_EOPNOTSUPP"):
        if needle not in gate:
            fail(f"gate sem {needle!r}")
    # Escrita de carga: -EPERM por construcao, sem retorno 0.
    for fn in ("rodin_battery_write_charge_current_ua",
               "rodin_battery_write_charge_voltage_uv",
               "rodin_battery_write_charge_enable"):
        m = re.search(rf"{fn}\([^)]*\)\s*\{{(.*?)\}}", gate, re.S)
        if not m or "-RODIN_BAT_EPERM" not in m.group(1):
            fail(f"{fn} sem -EPERM")
        if re.search(r"return\s+0\s*;", m.group(1)):
            fail(f"{fn} retorna 0")
    # SOC diagnostico com sanidade de faixa e frescor.
    for needle in ("RODIN_BAT_SOC_MAX_PCT 100", "RODIN_BAT_SOC_MIN_PCT 0",
                   "RODIN_BAT_SOC_MAX_AGE_MS", "-RODIN_BAT_ERANGE",
                   "-RODIN_BAT_ENODATA"):
        if needle not in gate:
            fail(f"SOC sem {needle!r}")
    # Nenhuma atuacao no driver/gate (fora de comentarios).
    code = re.sub(r"/\*.*?\*/", "", drv + gate, flags=re.S)
    code = re.sub(r"//.*", "", code)
    for bad in ("power_supply_register", "set_property", "regmap_write",
                "i2c_transfer", "i2c_smbus_write", "monitored-battery",
                "constant-charge-current",
                "constant-charge-voltage"):
        if bad in code:
            fail(f"atuacao proibida: {bad}")
    # Compatible: so o existente; nenhum ET7480 inventado.
    compats = re.findall(r'\.compatible\s*=\s*"([^"]+)"', drv)
    if compats != ["mediatek,mt6375-gauge"]:
        fail(f"compatibles inesperados: {compats}")
    if re.search(r'\.compatible\s*=\s*"[^"]*et7480[^"]*"', code, re.I):
        fail("compatible ET7480 inventado")
    # Flip em codigo: "ok" e "okay" habilitam no DT; espacamento livre.
    if re.search(r'status\s*=\s*"(?:ok|okay)"', code):
        fail("flip status ok/okay no driver/gate")
    # DTSI real: gauge/charger seguem disabled, sem flip.
    dtsi = read(DTSI)
    dtsi_code = re.sub(r"/\*.*?\*/", "", dtsi, flags=re.S)
    dtsi_code = re.sub(r"//.*", "", dtsi_code)
    if re.search(r'status\s*=\s*"(?:ok|okay)"', dtsi_code):
        fail("flip status ok/okay no charger-battery.dtsi")
    if '"ti,bq28z610"' not in dtsi or '"mediatek,mt6375-gauge"' not in dtsi:
        fail("DTSI sem compatibles esperados")
    # Kconfig/Makefile fragmentos coerentes, simbolo desligado.
    if "config BATTERY_RODIN_DIAG" not in kcfg or \
            "obj-$(CONFIG_BATTERY_RODIN_DIAG)" not in mk or \
            "rodin-battery-diag.o" not in mk:
        fail("Kconfig/Makefile incoerentes")
    # Doc registra diagnostico HW e travas.
    for needle in ("can't find et7480 charger", "NAO-FLASHABLE",
                   "-EPERM", "ti,bq28z610"):
        if needle not in doc:
            fail(f"doc sem {needle!r}")
    print("PASS bateria-et7480 fail-closed NAO-FLASHABLE")


if __name__ == "__main__":
    main()
