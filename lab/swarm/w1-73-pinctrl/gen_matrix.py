#!/usr/bin/env python3
"""Gera matrix.json + fixtures.json da lane w1-73-pinctrl (deterministico).

NAO-FLASHABLE, HW0, authorizes=false. Regras duplicadas de proposito
em check_pinctrl.py, que recomputa celula a celula de forma
independente e reprova divergencia.
"""
import json
import pathlib

HERE = pathlib.Path(__file__).resolve().parent
PINS = [9, 10, 21, 22, 32, 40, 41, 42, 43, 64, 65, 74, 75, 76,
        111, 131, 134, 143, 144, 145, 253, 255]
MUX0 = {21, 22, 32, 40, 41, 42, 43, 64, 65, 74, 75, 76,
        111, 131, 143, 144, 145}
OCCUPIED = {9, 10, 134, 253, 255}
CONSUMERS = {9: "touch-gt9916r-irq", 10: "dsi-te", 134: "touch-reset",
             253: "spmi-rcs-253", 255: "spmi-rcs-255"}
STATES = ("init", "default", "sleep", "idle")
ELECTRICAL = ("bias-pull-up", "bias-pull-down", "bias-disable",
              "drive-strength", "slew-rate")
PROPS = ("function-select", *ELECTRICAL, "input-enable", "output-value")
DEMAND = ("uart0", "uart1", "uart2", "uart3", "i2c", "spi", "dsi",
          "ufs", "spmi", "pwm")
ROW_NULL = ("selected_function", "hog", "pinctrl_names",
            "pinmux_specifier", "bias", "pull_value", "drive_ma",
            "slew_rate", "input_enable", "output_value", "eint_num",
            "eint_mux", "wakeup_source", "wakeup_capable", "debounce_ms")
DEMAND_NULL = ("pin", "mux", "pinmux_specifier", "pinctrl_names",
               "pinctrl_0", "pinctrl_1", "pinctrl_2", "pinctrl_3",
               "state_default", "state_sleep", "state_idle",
               "state_init", "hog")


def cfg(pin, prop, state):
    if pin in OCCUPIED:
        return "FORBIDDEN-CONFLICT"
    if prop in ELECTRICAL or state != "default":
        return "NAO-RODADO"
    return "BLOQUEADO"


def trans(pin, frm, to):
    if pin in OCCUPIED:
        return "FORBIDDEN-CONFLICT"
    if frm != to and "sleep" in (frm, to):
        return "FORBIDDEN-SLEEP-UNPROVEN"
    return "BLOQUEADO"


def build():
    rows = []
    for p in PINS:
        row = {"pin": p, "consumer": CONSUMERS.get(p),
               "mux_gpio": 0 if p in MUX0 else None,
               "gpio_mux0_status": ("PROVADO-MUX0" if p in MUX0
                                    else "BLOQUEADO"),
               "states_defined": [],
               "eint_support": "NO_EINT_SUPPORT",
               "in_gpio_ranges": p <= 234,
               "evidence_73": False, "enable": "tbd-73",
               "irq_delivery_proven_73": False,
               "wakeup_via_eint": "forbidden-unproven"}
        row.update({k: None for k in ROW_NULL})
        rows.append(row)
    demand = []
    for d in DEMAND:
        x = {"id": d, "states_defined": [], "shared_pin_allowed": False,
             "status": "BLOQUEADO", "enable": "tbd-73"}
        x.update({k: None for k in DEMAND_NULL})
        demand.append(x)
    return {
        "lane": "w1-73-pinctrl", "kernel": "7.3", "flashable": False,
        "hw_authorized": False, "authorizes": False,
        "eint_wakeup": "forbidden-unproven",
        "predecessor": "w36-73-pinctrl8 (cubo pino x funcao x demanda)",
        "facts_lane14": {
            "gpio_pins": 235, "no_eint_pins": 235, "func_alt": 0,
            "nfuncs_declared": 8, "mux0_proven_pins": sorted(MUX0),
            "eint_total_pin": 256, "mediatek_pins_copied": False,
            "pio_status": "disabled", "eint_status": "disabled"},
        "axes": {"pins": PINS, "occupied_pins": sorted(OCCUPIED),
                 "mux0_proven_pins": sorted(MUX0),
                 "states": list(STATES), "properties": list(PROPS),
                 "electrical_properties": list(ELECTRICAL),
                 "demand": list(DEMAND)},
        "counts": {"pins": 22, "states": 4, "properties": 8,
                   "electrical_properties": 5, "demand_instances": 10,
                   "inherited_cells_pinctrl8": 7631,
                   "cube_config_cells": 704,
                   "cube_config_forbidden_conflict": 160,
                   "cube_config_bloqueado": 51,
                   "cube_config_nao_rodado": 493,
                   "cube_transition_cells": 352,
                   "cube_transition_forbidden_conflict": 80,
                   "cube_transition_forbidden_sleep_unproven": 102,
                   "cube_transition_bloqueado": 170,
                   "new_cells": 1056, "total_accounted_cells": 8687,
                   "allowed_cells": 0,
                   "mux0_proven_cells_inherited": 17},
        "gates": {"G1_pinfunc_vendor": "BLOQUEADO",
                  "G2_eint_map_pino": "BLOQUEADO",
                  "G3_wakeup_suspend": "BLOQUEADO",
                  "G4_numeracao_235_256": "BLOQUEADO",
                  "G5_sysirq_pio": "NAO-RODADO",
                  "G6_binding_dtc": "NAO-RODADO",
                  "G7_consumidor_irq_hw": "BLOQUEADO",
                  "G8_conflito_mux_demanda": "BLOQUEADO",
                  "G9_sinal_pino_mux": "BLOQUEADO",
                  "G10_cubo_pino_funcao_demanda": "BLOQUEADO",
                  "G11_estados_transicoes_pinctrl": "BLOQUEADO",
                  "G12_config_eletrica": "NAO-RODADO"},
        "rows": rows, "demand": demand,
        "cube_config": {st: {prop: {str(p): cfg(p, prop, st)
                                     for p in PINS}
                             for prop in PROPS} for st in STATES},
        "cube_transition": {frm: {to: {str(p): trans(p, frm, to)
                                        for p in PINS}
                                  for to in STATES} for frm in STATES},
    }


FIXTURES = [
    {"id": "pass-base", "expect": "PASS"},
    {"id": "fail-authorizes-true", "expect": "FAIL",
     "path": "top.authorizes", "value": True},
    {"id": "fail-authorizes-string-false", "expect": "FAIL",
     "path": "top.authorizes", "value": "false"},
    {"id": "fail-flashable-true", "expect": "FAIL",
     "path": "top.flashable", "value": True},
    {"id": "fail-hw-1-int", "expect": "FAIL",
     "path": "top.hw_authorized", "value": 1},
    {"id": "fail-eint-wakeup-ok", "expect": "FAIL",
     "path": "top.eint_wakeup", "value": "okay"},
    {"id": "fail-cube-default-liberado", "expect": "FAIL",
     "path": "cube.default.function-select.41", "value": "PASS"},
    {"id": "fail-cube-mux0-promovido", "expect": "FAIL",
     "path": "cube.default.function-select.41", "value": "PROVADO-MUX0"},
    {"id": "fail-cube-ocupado-reconfig", "expect": "FAIL",
     "path": "cube.default.bias-pull-up.9", "value": "BLOQUEADO"},
    {"id": "fail-cube-eletrica-bloqueado", "expect": "FAIL",
     "path": "cube.default.drive-strength.64", "value": "BLOQUEADO"},
    {"id": "fail-cube-sleep-bloqueado", "expect": "FAIL",
     "path": "cube.sleep.function-select.41", "value": "BLOQUEADO"},
    {"id": "fail-cube-vazio", "expect": "FAIL",
     "path": "cube.idle.input-enable.41", "value": ""},
    {"id": "fail-tcube-sleep-liberado", "expect": "FAIL",
     "path": "tcube.default.sleep.41", "value": "PASS"},
    {"id": "fail-tcube-sleep-bloqueado", "expect": "FAIL",
     "path": "tcube.sleep.default.41", "value": "BLOQUEADO"},
    {"id": "fail-tcube-ocupado", "expect": "FAIL",
     "path": "tcube.default.idle.134", "value": "BLOQUEADO"},
    {"id": "fail-tcube-diagonal-pass", "expect": "FAIL",
     "path": "tcube.sleep.sleep.41", "value": "PASS"},
    {"id": "fail-demand-pinctrl-names", "expect": "FAIL",
     "path": "demand.uart0.pinctrl_names", "value": ["default", "sleep"]},
    {"id": "fail-demand-state-sleep", "expect": "FAIL",
     "path": "demand.i2c.state_sleep", "value": "i2c_sleep"},
    {"id": "fail-demand-hog-true", "expect": "FAIL",
     "path": "demand.spi.hog", "value": True},
    {"id": "fail-demand-mux-1", "expect": "FAIL",
     "path": "demand.uart0.mux", "value": 1},
    {"id": "fail-row-bias-inventado", "expect": "FAIL",
     "path": "rows.41.bias", "value": "pull-up"},
    {"id": "fail-row-drive-ma", "expect": "FAIL",
     "path": "rows.64.drive_ma", "value": 8},
    {"id": "fail-row-drive-negativo", "expect": "FAIL",
     "path": "rows.64.drive_ma", "value": -8},
    {"id": "fail-row-wakeup-capable", "expect": "FAIL",
     "path": "rows.41.wakeup_capable", "value": True},
    {"id": "fail-row-states-defined", "expect": "FAIL",
     "path": "rows.41.states_defined", "value": ["default"]},
    {"id": "fail-row-mux-bool", "expect": "FAIL",
     "path": "rows.41.mux_gpio", "value": False},
    {"id": "fail-gate-g11-aberto", "expect": "FAIL",
     "path": "gates.G11_estados_transicoes_pinctrl", "value": "PASS"},
    {"id": "fail-gate-g12-aberto", "expect": "FAIL",
     "path": "gates.G12_config_eletrica", "value": "okay"},
    {"id": "fail-counts-allowed-1", "expect": "FAIL",
     "path": "counts.allowed_cells", "value": 1},
    {"id": "fail-counts-bool", "expect": "FAIL",
     "path": "counts.allowed_cells", "value": False},
    {"id": "fail-counts-total", "expect": "FAIL",
     "path": "counts.total_accounted_cells", "value": 8688},
    {"id": "fail-facts-mediatek-pins", "expect": "FAIL",
     "path": "facts.mediatek_pins_copied", "value": True},
    {"id": "fail-axes-states", "expect": "FAIL",
     "path": "axes.states", "value": ["default"]},
    {"id": "fail-lane", "expect": "FAIL",
     "path": "top.lane", "value": "w36-73-pinctrl8"},
    {"id": "fail-kernel-66", "expect": "FAIL",
     "path": "top.kernel", "value": "6.6"},
    {"id": "fail-extra-key", "expect": "FAIL",
     "path": "top.extra_injetado", "value": True},
]


def main():
    (HERE / "matrix.json").write_text(
        json.dumps(build(), indent=1, ensure_ascii=False) + "\n")
    (HERE / "fixtures.json").write_text(
        json.dumps({"fixtures": FIXTURES}, indent=1,
                   ensure_ascii=False) + "\n")
    print(f"matrix.json + fixtures.json ({len(FIXTURES)} fixtures)")


if __name__ == "__main__":
    main()
