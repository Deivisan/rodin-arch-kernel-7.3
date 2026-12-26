#!/usr/bin/env python3
"""Checker fail-closed de descritor NFC/NCI (lane w1-73-nfc, Linux 7.3).

NAO-FLASHABLE, HW=0, authorizes=false. Valida um descritor JSON sintetico
de controlador NFC: barramento (I2C/SPI/UART) e endereco, IRQ, GPIOs
enable/firmware/irq, supplies, protocolos RF (A/B/F/V), modos
(poll/listen/p2p/card-emulation), clock, frame maximo e rota para
secure element (eSE/UICC). Nao afirma fatos de hardware MT6899/rodin:
chip, enderecos, GPIOs e limites sao os declarados no descritor e
conferidos apenas quanto a consistencia interna. Qualquer duvida de
tipo, campo ausente/desconhecido ou regra violada => FAIL (fail-closed).
"""
import json
import sys

TOP_KEYS = {"lane", "kernel", "flashable", "authorizes", "hw_evidence",
            "controllers"}
CTRL_KEYS = {"name", "bus", "irq", "gpios", "supplies", "protocols",
             "modes", "clock", "max_frame_bytes", "wakeup", "secure_element"}
BUS_TYPES = {"i2c", "spi", "uart"}
TRIGGERS = {"rising", "falling", "level-high", "level-low"}
GPIO_ROLES = {"enable", "firmware", "irq"}
PROTOCOLS = {"nfc-a", "nfc-b", "nfc-f", "nfc-v"}
MODES = {"poll", "listen", "p2p", "card-emulation"}
SE_TYPES = {"none", "ese", "uicc"}
# Frequencias de cristal/pll aceitas neste descritor sintetico (Hz).
CLOCK_HZ = {19200000, 26000000, 38400000, 52000000}
UV_MIN, UV_MAX = 1000000, 5500000  # faixa sã de supply, em microvolts


def is_int(x):
    return type(x) is int  # bool e subclasse de int: rejeitado aqui


def is_name(x):
    return type(x) is str and bool(x.strip())


def check_str_set(val, allowed, where, errs):
    """Lista nao-vazia, sem duplicados, subconjunto de allowed."""
    if type(val) is not list or not val:
        errs.append(f"{where}: lista nao-vazia obrigatoria")
        return set()
    if not all(type(v) is str for v in val):
        errs.append(f"{where}: itens devem ser strings")
        return set()
    if len(set(val)) != len(val):
        errs.append(f"{where}: item duplicado")
    bad = set(val) - allowed
    if bad:
        errs.append(f"{where}: valores desconhecidos {sorted(bad)}")
    return set(val) & allowed


def check(doc):
    errs = []
    if type(doc) is not dict or not doc:
        return ["documento vazio ou nao-objeto"]
    extra = set(doc) - TOP_KEYS
    if extra:
        errs.append(f"chaves desconhecidas: {sorted(extra)}")
    missing = TOP_KEYS - set(doc)
    if missing:
        errs.append(f"chaves ausentes: {sorted(missing)}")
        return errs
    if doc["lane"] != "w1-73-nfc":
        errs.append("lane != w1-73-nfc")
    if doc["kernel"] != "7.3":
        errs.append("kernel != 7.3")
    if doc["flashable"] is not False:
        errs.append("flashable deve ser false (bool)")
    if doc["authorizes"] is not False:
        errs.append("authorizes deve ser false (bool)")
    if not is_int(doc["hw_evidence"]) or doc["hw_evidence"] != 0:
        errs.append("hw_evidence deve ser inteiro 0")

    ctrls = doc["controllers"]
    if type(ctrls) is not list or not ctrls:
        errs.append("controllers: lista nao-vazia obrigatoria")
        return errs

    names, bus_addrs, irqs, gpio_lines = set(), {}, {}, {}
    for c in ctrls:
        if type(c) is not dict or set(c) != CTRL_KEYS:
            errs.append(f"controller: chaves devem ser {sorted(CTRL_KEYS)}")
            continue
        name = c["name"]
        if not is_name(name):
            errs.append("controller: nome vazio/invalido")
            name = "?"
        elif name in names:
            errs.append(f"nome duplicado {name}")
        names.add(name)

        # --- barramento + endereco (faixa depende do tipo)
        bus = c["bus"]
        if type(bus) is not dict or set(bus) != {"type", "id", "address"}:
            errs.append(f"{name}: bus deve ser {{type,id,address}}")
        elif bus["type"] not in BUS_TYPES:
            errs.append(f"{name}: bus.type {bus['type']!r} desconhecido")
        elif not (is_int(bus["id"]) and bus["id"] >= 0
                  and is_int(bus["address"])):
            errs.append(f"{name}: bus id/address inteiros, id>=0")
        else:
            addr, bt = bus["address"], bus["type"]
            # i2c: 7 bits, 0x00-0x07 e 0x78-0x7f reservados; spi: chip-select;
            # uart: sem endereco de escravo, address deve ser 0.
            ok = {"i2c": 0x08 <= addr <= 0x77,
                  "spi": 0 <= addr <= 7,
                  "uart": addr == 0}[bt]
            if not ok:
                errs.append(f"{name}: address {addr} invalido para {bt}")
            key = (bt, bus["id"], addr)
            if key in bus_addrs:
                errs.append(f"endereco de barramento duplicado {key}: "
                            f"{bus_addrs[key]} x {name}")
            bus_addrs[key] = name

        # --- IRQ: numero unico >0, trigger conhecido
        irq = c["irq"]
        if type(irq) is not dict or set(irq) != {"number", "trigger"}:
            errs.append(f"{name}: irq deve ser {{number,trigger}}")
        else:
            if not is_int(irq["number"]) or irq["number"] <= 0:
                errs.append(f"{name}: irq.number inteiro >0")
            elif irq["number"] in irqs:
                errs.append(f"irq duplicada: {irq['number']} "
                            f"({irqs[irq['number']]} x {name})")
            else:
                irqs[irq["number"]] = name
            if irq["trigger"] not in TRIGGERS:
                errs.append(f"{name}: irq.trigger {irq['trigger']!r} invalido")

        # --- GPIOs enable/firmware/irq: linha globalmente unica
        gpios = c["gpios"]
        if type(gpios) is not dict or set(gpios) != GPIO_ROLES:
            errs.append(f"{name}: gpios deve ter exatamente {sorted(GPIO_ROLES)}")
        else:
            for role in sorted(GPIO_ROLES):
                g = gpios[role]
                if type(g) is not dict or set(g) != {"chip", "line",
                                                     "active_low"}:
                    errs.append(f"{name}.{role}: gpio deve ser "
                                "{chip,line,active_low}")
                    continue
                if not is_name(g["chip"]) or not is_int(g["line"]) \
                        or g["line"] < 0:
                    errs.append(f"{name}.{role}: chip nao-vazio, line int >=0")
                    continue
                if type(g["active_low"]) is not bool:
                    errs.append(f"{name}.{role}: active_low deve ser bool")
                key = (g["chip"], g["line"])
                if key in gpio_lines:
                    errs.append(f"gpio duplicado {key}: "
                                f"{gpio_lines[key]} x {name}.{role}")
                gpio_lines[key] = f"{name}.{role}"

        # --- supplies: nome unico, janela de tensao sã e ordenada
        supplies = c["supplies"]
        if type(supplies) is not list or not supplies:
            errs.append(f"{name}: supplies lista nao-vazia obrigatoria")
        else:
            seen = set()
            for s in supplies:
                if type(s) is not dict or set(s) != {"name", "min_uv",
                                                     "max_uv"}:
                    errs.append(f"{name}: supply deve ser "
                                "{name,min_uv,max_uv}")
                    continue
                if not is_name(s["name"]) or s["name"] in seen:
                    errs.append(f"{name}: supply nome invalido/duplicado")
                seen.add(s["name"])
                if not (is_int(s["min_uv"]) and is_int(s["max_uv"])):
                    errs.append(f"{name}.{s['name']}: min_uv/max_uv inteiros")
                elif not (UV_MIN <= s["min_uv"] <= s["max_uv"] <= UV_MAX):
                    errs.append(f"{name}.{s['name']}: exige {UV_MIN} <= min_uv"
                                f" <= max_uv <= {UV_MAX}")

        # --- protocolos e modos, com coerencia entre modos
        protos = check_str_set(c["protocols"], PROTOCOLS,
                               f"{name}.protocols", errs)
        modes = check_str_set(c["modes"], MODES, f"{name}.modes", errs)
        if "poll" not in modes:
            errs.append(f"{name}: modes deve incluir poll")
        if "card-emulation" in modes and "listen" not in modes:
            errs.append(f"{name}: card-emulation exige listen")
        if "p2p" in modes and not {"poll", "listen"} <= modes:
            errs.append(f"{name}: p2p exige poll+listen")

        # --- clock, frame, wakeup
        clock = c["clock"]
        if type(clock) is not dict or set(clock) != {"source", "freq_hz"}:
            errs.append(f"{name}: clock deve ser {{source,freq_hz}}")
        else:
            if clock["source"] not in {"xtal", "pll"}:
                errs.append(f"{name}: clock.source {clock['source']!r} invalido")
            if not is_int(clock["freq_hz"]) or clock["freq_hz"] not in CLOCK_HZ:
                errs.append(f"{name}: clock.freq_hz fora do conjunto aceito")
        if not is_int(c["max_frame_bytes"]) \
                or not (32 <= c["max_frame_bytes"] <= 4096):
            errs.append(f"{name}: max_frame_bytes inteiro em [32,4096]")
        if type(c["wakeup"]) is not bool:
            errs.append(f"{name}: wakeup deve ser bool")

        # --- secure element: rota so existe com SE, e so p/ protocolo ativo
        se = c["secure_element"]
        if type(se) is not dict or set(se) != {"type", "routes"}:
            errs.append(f"{name}: secure_element deve ser {{type,routes}}")
        elif se["type"] not in SE_TYPES:
            errs.append(f"{name}: secure_element.type {se['type']!r} invalido")
        elif se["type"] == "none":
            if se["routes"] != []:
                errs.append(f"{name}: sem SE, routes deve ser []")
        else:
            routes = check_str_set(se["routes"], PROTOCOLS,
                                   f"{name}.secure_element.routes", errs)
            if not routes <= protos:
                errs.append(f"{name}: rota SE para protocolo nao ativo "
                            f"{sorted(routes - protos)}")
            if "card-emulation" not in modes:
                errs.append(f"{name}: SE exige modo card-emulation")
    return errs


def main(argv):
    if len(argv) != 2:
        print("uso: check_nfc.py <descritor.json>")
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
    print("PASS descritor NFC consistente (NAO-FLASHABLE, HW=0)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
