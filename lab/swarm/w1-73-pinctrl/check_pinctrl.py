#!/usr/bin/env python3
"""Checker fail-closed w1-73-pinctrl: estados pinctrl x config eletrica.

Offline, stdlib only. PASS = forma apenas; NAO-FLASHABLE, HW0,
authorizes=false, nao autoriza flash/reboot/UFS/DL0/escrita no rodin.
Angulo novo pos w36-73-pinctrl8 (cubo pino x funcao x demanda, 7631
celulas contabilizadas): aqui os eixos sao ESTADO (init/default/
sleep/idle) e PROPRIEDADE de config (function-select, bias-*,
drive-strength, slew-rate, input-enable, output-value).
  cubo config:    22 pinos x 8 propriedades x 4 estados = 704
  cubo transicao: 22 pinos x 4 de-estado x 4 para-estado = 352
  novas 1056, contabilizadas 8687, ZERO celula liberada.
Precedencia config: pino ocupado FORBIDDEN-CONFLICT > propriedade
eletrica (bias/drive/slew) NAO-RODADO > estado != default NAO-RODADO
> default BLOQUEADO (mux/direcao null). Transicao: ocupado
FORBIDDEN-CONFLICT > envolve sleep (fora diagonal)
FORBIDDEN-SLEEP-UNPROVEN (wakeup EINT forbidden-unproven) >
BLOQUEADO (estado nao definido, pinctrl_names null).
Uso: python3 check_pinctrl.py [matrix.json] [--fixtures]
"""
import collections
import copy
import json
import pathlib
import sys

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
GATES = {"G1_pinfunc_vendor", "G2_eint_map_pino", "G3_wakeup_suspend",
         "G4_numeracao_235_256", "G5_sysirq_pio", "G6_binding_dtc",
         "G7_consumidor_irq_hw", "G8_conflito_mux_demanda",
         "G9_sinal_pino_mux", "G10_cubo_pino_funcao_demanda",
         "G11_estados_transicoes_pinctrl", "G12_config_eletrica"}
CLOSED = {"BLOQUEADO", "NAO-RODADO"}
ALLOWED = {"PASS", "OK", "PROVADO", "PROVADO-MUX0", "ALLOWED", "okay"}
COUNTS = {"pins": 22, "states": 4, "properties": 8,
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
          "allowed_cells": 0, "mux0_proven_cells_inherited": 17}
TOP_KEYS = {"lane", "kernel", "flashable", "hw_authorized", "authorizes",
            "eint_wakeup", "predecessor", "facts_lane14", "axes",
            "counts", "gates", "rows", "demand", "cube_config",
            "cube_transition"}
ROW_NULL = ("selected_function", "hog", "pinctrl_names",
            "pinmux_specifier", "bias", "pull_value", "drive_ma",
            "slew_rate", "input_enable", "output_value", "eint_num",
            "eint_mux", "wakeup_source", "wakeup_capable", "debounce_ms")
DEMAND_NULL = ("pin", "mux", "pinmux_specifier", "pinctrl_names",
               "pinctrl_0", "pinctrl_1", "pinctrl_2", "pinctrl_3",
               "state_default", "state_sleep", "state_idle",
               "state_init", "hog")


def expected_config(pin, prop, state):
    if pin in OCCUPIED:
        return "FORBIDDEN-CONFLICT"
    if prop in ELECTRICAL:
        return "NAO-RODADO"
    if state != "default":
        return "NAO-RODADO"
    return "BLOQUEADO"


def expected_transition(pin, frm, to):
    if pin in OCCUPIED:
        return "FORBIDDEN-CONFLICT"
    if frm != to and "sleep" in (frm, to):
        return "FORBIDDEN-SLEEP-UNPROVEN"
    return "BLOQUEADO"


def validate(m):
    e = []

    def chk(cond, msg):
        if not cond:
            e.append(msg)

    if not isinstance(m, dict):
        return ["top nao-dict"]
    chk(set(m) == TOP_KEYS, f"top keys {sorted(set(m) ^ TOP_KEYS)}")
    chk(m.get("lane") == "w1-73-pinctrl", "lane")
    chk(m.get("kernel") == "7.3", "kernel")
    for k in ("flashable", "hw_authorized", "authorizes"):
        chk(m.get(k) is False, f"{k}!=false")
    chk(m.get("eint_wakeup") == "forbidden-unproven", "eint_wakeup")
    chk("w36-73-pinctrl8" in str(m.get("predecessor", "")), "predecessor")
    facts = m.get("facts_lane14", {})
    chk(facts.get("gpio_pins") == 235 and facts.get("no_eint_pins") == 235,
        "facts 235")
    chk(facts.get("func_alt") == 0 and facts.get("nfuncs_declared") == 8,
        "facts func_alt/nfuncs")
    chk(facts.get("mux0_proven_pins") == sorted(MUX0), "facts mux0 pins")
    chk(facts.get("eint_total_pin") == 256, "facts eint 256")
    chk(facts.get("mediatek_pins_copied") is False, "mediatek,pins copiado")
    chk(facts.get("pio_status") == "disabled"
        and facts.get("eint_status") == "disabled", "pio/eint disabled")
    axes = m.get("axes", {})
    chk(axes.get("pins") == PINS, "axes pins")
    chk(axes.get("occupied_pins") == sorted(OCCUPIED), "axes occupied")
    chk(axes.get("mux0_proven_pins") == sorted(MUX0), "axes mux0")
    chk(axes.get("states") == list(STATES), "axes states")
    chk(axes.get("properties") == list(PROPS), "axes properties")
    chk(axes.get("electrical_properties") == list(ELECTRICAL),
        "axes electrical")
    chk(axes.get("demand") == list(DEMAND), "axes demand")
    chk(m.get("counts") == COUNTS, f"counts {m.get('counts')}")
    # bool nao pode passar por int nas contagens
    chk(all(type(v) is int for v in m.get("counts", {}).values()),
        "counts tipo")
    gates = m.get("gates", {})
    chk(set(gates) == GATES, "gates set")
    chk(all(v in CLOSED for v in gates.values()), "gate aberto")
    chk(gates.get("G11_estados_transicoes_pinctrl") == "BLOQUEADO", "G11")
    chk(gates.get("G12_config_eletrica") == "NAO-RODADO", "G12")

    rows = m.get("rows", [])
    chk([r.get("pin") for r in rows] == PINS, "rows pins")
    for r in rows:
        p = r.get("pin")
        chk(r.get("consumer") == CONSUMERS.get(p), f"row {p} consumer")
        chk(r.get("mux_gpio") == (0 if p in MUX0 else None)
            and type(r.get("mux_gpio")) is (int if p in MUX0 else type(None)),
            f"row {p} mux_gpio")
        chk(r.get("gpio_mux0_status")
            == ("PROVADO-MUX0" if p in MUX0 else "BLOQUEADO"),
            f"row {p} mux0 status")
        for k in ROW_NULL:
            chk(r.get(k) is None, f"row {p} {k} nao-null")
        chk(r.get("states_defined") == [], f"row {p} states_defined")
        chk(r.get("eint_support") == "NO_EINT_SUPPORT", f"row {p} eint")
        chk(r.get("in_gpio_ranges") is (p <= 234), f"row {p} ranges")
        chk(r.get("evidence_73") is False and r.get("enable") == "tbd-73",
            f"row {p} evidence/enable")
        chk(r.get("irq_delivery_proven_73") is False, f"row {p} irq")
        chk(r.get("wakeup_via_eint") == "forbidden-unproven",
            f"row {p} wakeup")

    demand = {d.get("id"): d for d in m.get("demand", [])}
    chk(list(demand) == list(DEMAND), "demand ids")
    for d in DEMAND:
        x = demand.get(d, {})
        for k in DEMAND_NULL:
            chk(x.get(k) is None, f"demand {d} {k} nao-null")
        chk(x.get("states_defined") == [], f"demand {d} states")
        chk(x.get("shared_pin_allowed") is False, f"demand {d} shared")
        chk(x.get("status") == "BLOQUEADO" and x.get("enable") == "tbd-73",
            f"demand {d} status/enable")

    cube = m.get("cube_config", {})
    chk(list(cube) == list(STATES), "cube config states")
    hist = collections.Counter()
    for st in STATES:
        chk(list(cube.get(st, {})) == list(PROPS), f"cube {st} props")
        for prop in PROPS:
            cells = cube.get(st, {}).get(prop, {})
            chk(list(cells) == [str(p) for p in PINS],
                f"cube {st}.{prop} pins")
            for p in PINS:
                v = cells.get(str(p))
                hist[v] += 1
                if v != expected_config(p, prop, st):
                    e.append(f"cube {st}.{prop}.{p}={v} esperado "
                             f"{expected_config(p, prop, st)}")
                if v in ALLOWED:
                    e.append(f"cube {st}.{prop}.{p} liberada")
    chk(hist == {"FORBIDDEN-CONFLICT": 160, "BLOQUEADO": 51,
                 "NAO-RODADO": 493}, f"cube hist {dict(hist)}")

    tcube = m.get("cube_transition", {})
    chk(list(tcube) == list(STATES), "tcube from states")
    thist = collections.Counter()
    for frm in STATES:
        chk(list(tcube.get(frm, {})) == list(STATES), f"tcube {frm} to")
        for to in STATES:
            cells = tcube.get(frm, {}).get(to, {})
            chk(list(cells) == [str(p) for p in PINS],
                f"tcube {frm}->{to} pins")
            for p in PINS:
                v = cells.get(str(p))
                thist[v] += 1
                if v != expected_transition(p, frm, to):
                    e.append(f"tcube {frm}->{to}.{p}={v} esperado "
                             f"{expected_transition(p, frm, to)}")
                if v in ALLOWED:
                    e.append(f"tcube {frm}->{to}.{p} liberada")
    chk(thist == {"FORBIDDEN-CONFLICT": 80,
                  "FORBIDDEN-SLEEP-UNPROVEN": 102, "BLOQUEADO": 170},
        f"tcube hist {dict(thist)}")
    return e


def mutate(m, path, value):
    parts = path.split(".")
    head = parts[0]
    if head == "cube":        # cube.<state>.<prop>.<pin>
        m["cube_config"][parts[1]][parts[2]][parts[3]] = value
    elif head == "tcube":     # tcube.<from>.<to>.<pin>
        m["cube_transition"][parts[1]][parts[2]][parts[3]] = value
    elif head == "demand":    # demand.<id>.<field>
        next(d for d in m["demand"] if d["id"] == parts[1])[parts[2]] = value
    elif head == "rows":      # rows.<pin>.<field>
        row = next(r for r in m["rows"] if r["pin"] == int(parts[1]))
        row[parts[2]] = value
    elif head in ("counts", "gates", "facts", "axes"):
        key = {"counts": "counts", "gates": "gates",
               "facts": "facts_lane14", "axes": "axes"}[head]
        m[key][parts[1]] = value
    elif head == "top":
        m[parts[1]] = value
    else:
        raise ValueError(f"path desconhecido: {path}")
    return m


def run_fixtures(matrix, fixtures):
    out = []
    for fx in fixtures:
        m = copy.deepcopy(matrix)
        if "path" in fx:
            mutate(m, fx["path"], fx.get("value"))
        errs = validate(m)
        got = "PASS" if not errs else "FAIL"
        out.append((fx["id"], fx["expect"], got, got == fx["expect"],
                    errs[:2]))
    return out


def main(argv):
    args = [a for a in argv if not a.startswith("--")]
    path = pathlib.Path(args[0]) if args else HERE / "matrix.json"
    try:
        matrix = json.loads(path.read_text())
    except Exception as exc:  # fail-closed: ilegivel = FAIL, rc!=0
        print(f"FAIL leitura: {exc}")
        return 1
    errs = validate(matrix)
    if errs:
        print(f"FAIL forma ({len(errs)}): " + "; ".join(errs[:10]))
        return 1
    print("PASS forma: cubo config 704 (160 conflict/51 bloqueado/"
          "493 nao-rodado) + cubo transicao 352 (80 conflict/"
          "102 sleep-unproven/170 bloqueado), allowed=0, "
          "estados/config null, NAO-FLASHABLE HW0 authorizes=false")
    if "--fixtures" in argv:
        fixtures = json.loads((HERE / "fixtures.json").read_text())["fixtures"]
        if len(fixtures) < 12:
            print(f"FAIL fixtures {len(fixtures)} < 12")
            return 1
        results = run_fixtures(matrix, fixtures)
        bad = [r for r in results if not r[3]]
        for fid, exp, got, ok, why in results:
            print(f"  fixture {fid}: expect={exp} got={got} "
                  f"{'OK' if ok else 'MISMATCH ' + str(why)}")
        print(f"fixtures {len(results) - len(bad)}/{len(results)} OK")
        return 1 if bad else 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
