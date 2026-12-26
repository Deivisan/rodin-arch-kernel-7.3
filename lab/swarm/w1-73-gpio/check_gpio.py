#!/usr/bin/env python3
"""Checker fail-closed de contrato GPIO consumidor/linha (w1-73-gpio, 7.3).

NAO-FLASHABLE, HW=0, authorizes=false. Valida descritor JSON sintetico:
linhas (offset/nome/direcao/bias/drive/active-low/initial/hog), offsets
reservados e consumidores (flags estilo gpiod, trigger, wakeup).
Nao afirma fatos MT6899/rodin (ngpio, offsets e nomes sao declarados no
descritor; consistencia interna apenas). Diferente de w1-73-pinctrl
(estados x config eletrica) e w4-73-gpio (banks/EINT/flip): aqui o eixo e
o contrato linha<->consumidor. Qualquer duvida => FAIL.
"""
import json
import re
import sys

TOP = {"lane", "kernel", "flashable", "authorizes", "hw_evidence",
       "ngpio", "lines", "reserved_offsets", "consumers"}
LINE_KEYS = {"offset", "name", "direction", "bias", "drive",
             "active_low", "initial", "hog"}
CONS_KEYS = {"name", "line", "flags", "trigger", "wakeup"}
DIRECTIONS = {"in", "out"}
BIASES = {"none", "pull-up", "pull-down", "disable"}
DRIVES = {"push-pull", "open-drain", "open-source"}
TRIGGERS = {"none", "rising", "falling", "both", "level-high", "level-low"}
FLAGS = {"input", "output", "active-low", "open-drain", "open-source",
         "bias-pull-up", "bias-pull-down", "bias-disable"}
NAME_RE = re.compile(r"^[a-z0-9][a-z0-9_-]*$")


def is_int(x):
    return type(x) is int  # bool rejeitado


def is_name(x):
    return type(x) is str and bool(NAME_RE.match(x))


def check(doc):
    errs = []
    if type(doc) is not dict or not doc:
        return ["documento vazio ou nao-objeto"]
    if set(doc) - TOP:
        errs.append(f"chaves desconhecidas: {sorted(set(doc) - TOP)}")
    if TOP - set(doc):
        errs.append(f"chaves ausentes: {sorted(TOP - set(doc))}")
        return errs
    if doc["lane"] != "w1-73-gpio":
        errs.append("lane != w1-73-gpio")
    if doc["kernel"] != "7.3":
        errs.append("kernel != 7.3")
    if doc["flashable"] is not False:
        errs.append("flashable deve ser false (bool)")
    if doc["authorizes"] is not False:
        errs.append("authorizes deve ser false (bool)")
    if not is_int(doc["hw_evidence"]) or doc["hw_evidence"] != 0:
        errs.append("hw_evidence deve ser inteiro 0")
    ngpio = doc["ngpio"]
    if not is_int(ngpio) or not (1 <= ngpio <= 1024):
        errs.append("ngpio inteiro em [1,1024]")
        ngpio = None

    def in_range(v):
        return is_int(v) and ngpio is not None and 0 <= v < ngpio

    # --- reservados
    reserved = doc["reserved_offsets"]
    if type(reserved) is not list or not all(in_range(v) for v in reserved):
        errs.append("reserved_offsets: lista de inteiros em [0,ngpio)")
        reserved = [v for v in reserved if is_int(v)] if type(reserved) is list else []
    if len(set(reserved)) != len(reserved):
        errs.append("reserved_offsets duplicado")
    reserved = set(reserved)

    # --- linhas
    names, by_offset = set(), {}
    lines = doc["lines"]
    if type(lines) is not list or not lines:
        errs.append("lines deve ser lista nao-vazia")
        lines = lines if type(lines) is list else []
    for ln in lines:
        if type(ln) is not dict or set(ln) != LINE_KEYS:
            errs.append(f"line: chaves devem ser {sorted(LINE_KEYS)}")
            continue
        name = ln["name"]
        if not is_name(name):
            errs.append(f"line: nome invalido {name!r}")
            name = repr(name)
        elif name in names:
            errs.append(f"nome duplicado: {name}")
        names.add(name)
        if not in_range(ln["offset"]):
            errs.append(f"{name}: offset inteiro em [0,ngpio)")
        elif ln["offset"] in by_offset:
            errs.append(f"offset duplicado: {ln['offset']}")
        elif ln["offset"] in reserved:
            errs.append(f"{name}: offset {ln['offset']} reservado")
        else:
            by_offset[ln["offset"]] = ln
        if ln["direction"] not in DIRECTIONS:
            errs.append(f"{name}: direction {ln['direction']!r} invalida")
        if ln["bias"] not in BIASES:
            errs.append(f"{name}: bias {ln['bias']!r} invalido")
        if ln["drive"] not in DRIVES:
            errs.append(f"{name}: drive {ln['drive']!r} invalido")
        if type(ln["active_low"]) is not bool or type(ln["hog"]) is not bool:
            errs.append(f"{name}: active_low/hog devem ser bool")
        # initial: saida exige 0/1; entrada exige null (sem output-value)
        if ln["direction"] == "out":
            if not is_int(ln["initial"]) or ln["initial"] not in (0, 1):
                errs.append(f"{name}: saida exige initial inteiro 0/1")
        elif ln["direction"] == "in" and ln["initial"] is not None:
            errs.append(f"{name}: entrada exige initial null")
        if ln["drive"] in ("open-drain", "open-source") and ln["direction"] != "out":
            errs.append(f"{name}: {ln['drive']} exige direction=out")

    # --- consumidores: exclusividade, flags x linha, trigger/wakeup
    consumers = doc["consumers"]
    if type(consumers) is not list:
        errs.append("consumers deve ser lista")
        consumers = []
    claimed = {}
    for c in consumers:
        if type(c) is not dict or set(c) != CONS_KEYS:
            errs.append(f"consumer: chaves devem ser {sorted(CONS_KEYS)}")
            continue
        name = c["name"]
        if not is_name(name):
            errs.append(f"consumer: nome invalido {name!r}")
            name = repr(name)
        elif name in names:
            errs.append(f"nome duplicado: {name}")
        names.add(name)
        if type(c["wakeup"]) is not bool:
            errs.append(f"{name}: wakeup deve ser bool")
        if c["trigger"] not in TRIGGERS:
            errs.append(f"{name}: trigger {c['trigger']!r} invalido")
        flags = c["flags"]
        if type(flags) is not list or not all(type(f) is str for f in flags):
            errs.append(f"{name}: flags deve ser lista de strings")
            flags = []
        if len(set(flags)) != len(flags):
            errs.append(f"{name}: flag duplicada")
        if set(flags) - FLAGS:
            errs.append(f"{name}: flags desconhecidas {sorted(set(flags) - FLAGS)}")
        fset = set(flags)
        if {"input", "output"} <= fset:
            errs.append(f"{name}: flags input+output conflitantes")
        if len(fset & {"open-drain", "open-source"}) > 1:
            errs.append(f"{name}: flags de drive conflitantes")
        if len(fset & {"bias-pull-up", "bias-pull-down", "bias-disable"}) > 1:
            errs.append(f"{name}: flags de bias conflitantes")
        if not is_int(c["line"]) or c["line"] not in by_offset:
            errs.append(f"{name}: line {c['line']!r} sem linha definida")
            continue
        ln = by_offset[c["line"]]
        if c["line"] in claimed:
            errs.append(f"linha {c['line']} com dois consumidores: "
                        f"{claimed[c['line']]} x {name}")
        claimed[c["line"]] = name
        if ln["hog"] is True:
            errs.append(f"{name}: linha {c['line']} e hog, sem consumidor")
        # flags nao podem contradizer a linha (omissao e permitida)
        if "input" in fset and ln["direction"] != "in":
            errs.append(f"{name}: flag input em linha out")
        if "output" in fset and ln["direction"] != "out":
            errs.append(f"{name}: flag output em linha in")
        if ("active-low" in fset) != (ln["active_low"] is True) and "active-low" in fset:
            errs.append(f"{name}: flag active-low em linha active-high")
        for drv in ("open-drain", "open-source"):
            if drv in fset and ln["drive"] != drv:
                errs.append(f"{name}: flag {drv} != drive {ln['drive']}")
        for bias in ("pull-up", "pull-down", "disable"):
            if f"bias-{bias}" in fset and ln["bias"] != bias:
                errs.append(f"{name}: flag bias-{bias} != bias {ln['bias']}")
        if ln["direction"] == "out" and c["trigger"] != "none":
            errs.append(f"{name}: trigger em linha de saida")
        if c["wakeup"] is True and c["trigger"] in ("none", None):
            errs.append(f"{name}: wakeup exige trigger != none")
    return errs


def main(argv):
    if len(argv) != 2:
        print("uso: check_gpio.py <descritor.json>")
        return 2
    try:
        with open(argv[1], encoding="utf-8") as fh:
            doc = json.load(fh)
    except (OSError, ValueError) as exc:
        print(f"FAIL leitura: {exc}")
        return 2
    errs = check(doc)
    if errs:
        for e in errs:
            print(f"FAIL {e}")
        return 1
    print("PASS contrato GPIO consistente (NAO-FLASHABLE, HW=0)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
