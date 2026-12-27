#!/usr/bin/env python3
"""Checker fail-closed de barramentos I2C (lane w1-73-i2c, Linux 7.3).

NAO-FLASHABLE, HW=0, authorizes=false. Valida um descritor JSON sintetico
de barramentos I2C estilo MTK (id/reg/IRQ/clock, velocidade e timing SCL,
enderecamento 7/10-bit, dispositivos por barramento, canais DMA e pull-up).
Nao afirma fatos de hardware MT6899/rodin: ids, enderecos, IRQs, clocks e
limites sao os declarados no descritor e conferidos apenas quanto a
consistencia interna e as regras publicas do protocolo I2C (faixas de
endereco reservadas, velocidades padrao, periodo SCL = high+low).
Qualquer duvida de tipo, campo ausente/desconhecido ou regra violada
=> FAIL (fail-closed).
"""
import json
import re
import sys

TOP_KEYS = {"lane", "kernel", "flashable", "authorizes", "hw_evidence", "buses"}
BUS_KEYS = {"name", "id", "reg", "irq", "clock_hz", "speed_hz", "timing",
            "addressing_bits", "pullup_ohms", "dma_channels", "devices"}
TIMING_KEYS = {"scl_high_ns", "scl_low_ns"}
DEVICE_KEYS = {"name", "addr", "compatible"}
# Compatible DT 'vendor,part': exatamente uma virgula, os dois lados
# nao-vazios comecando em [a-z0-9], minusculas, sem espaco. So exigir
# uma virgula aceitava ',touch', 'vendor,' e 'vendor,touch,extra',
# que nenhum binding/driver casa (fail-open de contrato).
COMPATIBLE_RE = re.compile(
    r"[a-z0-9][a-z0-9._-]*,[a-z0-9][a-z0-9._+-]*")
# Velocidades padrao I2C (Hz): standard, fast, fast-plus, high-speed.
SPEEDS = {100_000, 400_000, 1_000_000, 3_400_000}
# Minimos de tHIGH/tLOW por velocidade (ns, especificacao I2C UM10204).
TIMING_MIN = {100_000: (4_000, 4_700), 400_000: (600, 1_300),
              1_000_000: (260, 500), 3_400_000: (60, 160)}


def is_int(x):
    return type(x) is int  # bool e subclasse de int: rejeitado aqui


def is_name(x):
    return type(x) is str and bool(x.strip()) and x == x.strip()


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
    if doc["lane"] != "w1-73-i2c":
        errs.append("lane != w1-73-i2c")
    if doc["kernel"] != "7.3":
        errs.append("kernel != 7.3")
    if doc["flashable"] is not False:
        errs.append("flashable deve ser false (bool)")
    if doc["authorizes"] is not False:
        errs.append("authorizes deve ser false (bool)")
    if not is_int(doc["hw_evidence"]) or doc["hw_evidence"] != 0:
        errs.append("hw_evidence deve ser inteiro 0")
    buses = doc["buses"]
    if type(buses) is not list or not buses:
        errs.append("buses deve ser lista nao-vazia")
        return errs

    names, ids, irqs, spans, dma_all = set(), set(), {}, [], {}

    def reg_name(n, where):
        if not is_name(n):
            errs.append(f"{where}: nome vazio/invalido")
        elif n in names:
            errs.append(f"{where}: nome duplicado {n}")
        else:
            names.add(n)

    for b in buses:
        if type(b) is not dict or set(b) != BUS_KEYS:
            errs.append(f"bus: chaves devem ser {sorted(BUS_KEYS)}")
            continue
        name = b["name"]
        reg_name(name, "bus")
        if not is_int(b["id"]) or b["id"] < 0:
            errs.append(f"{name}: id inteiro >=0")
        elif b["id"] in ids:
            errs.append(f"bus id duplicado: {b['id']}")
        else:
            ids.add(b["id"])
        reg = b["reg"]
        if not (type(reg) is list and len(reg) == 2
                and all(is_int(v) for v in reg)):
            errs.append(f"{name}: reg deve ser [base,size] inteiros")
        elif reg[0] < 0 or reg[1] <= 0 or reg[0] % 0x1000 or reg[1] % 0x1000:
            errs.append(f"{name}: reg base>=0 size>0 alinhado a 4K")
        else:
            spans.append((reg[0], reg[0] + reg[1], name))
        if not is_int(b["irq"]) or b["irq"] <= 0:
            errs.append(f"{name}: irq inteiro >0")
        elif b["irq"] in irqs:
            errs.append(f"irq duplicada: {b['irq']} ({irqs[b['irq']]} x {name})")
        else:
            irqs[b["irq"]] = name
        clock, speed = b["clock_hz"], b["speed_hz"]
        if not is_int(clock) or clock <= 0:
            errs.append(f"{name}: clock_hz inteiro >0")
            clock = None
        if not is_int(speed) or speed not in SPEEDS:
            errs.append(f"{name}: speed_hz fora das velocidades padrao {sorted(SPEEDS)}")
            speed = None
        # Divisor inteiro plausivel: clock deve ser multiplo >=2x do SCL
        # (geracao de SCL por divisao; razao nao-inteira = timing inventado).
        if clock and speed and (clock < 2 * speed or clock % speed):
            errs.append(f"{name}: clock_hz deve ser multiplo inteiro >=2x de speed_hz")
        t = b["timing"]
        if type(t) is not dict or set(t) != TIMING_KEYS or not all(
                is_int(t.get(k)) and t[k] > 0 for k in TIMING_KEYS):
            errs.append(f"{name}: timing {{scl_high_ns,scl_low_ns}} inteiros >0")
        elif speed:
            hi_min, lo_min = TIMING_MIN[speed]
            if t["scl_high_ns"] < hi_min or t["scl_low_ns"] < lo_min:
                errs.append(f"{name}: timing abaixo do minimo p/ {speed} Hz")
            period_ns = 1_000_000_000 // speed
            total = t["scl_high_ns"] + t["scl_low_ns"]
            # high+low nao pode prometer periodo menor que o da velocidade
            # (tolerancia de 1%: arredondamento de ns), nem folga absurda >2x.
            if total * 100 < period_ns * 99 or total > 2 * period_ns:
                errs.append(f"{name}: scl_high+low={total}ns incompativel "
                            f"com periodo {period_ns}ns de {speed} Hz")
        bits = b["addressing_bits"]
        if not is_int(bits) or bits not in (7, 10):
            errs.append(f"{name}: addressing_bits deve ser 7 ou 10")
            bits = None
        if not is_int(b["pullup_ohms"]) or not (500 <= b["pullup_ohms"] <= 100_000):
            errs.append(f"{name}: pullup_ohms inteiro em [500,100000]")
        dma = b["dma_channels"]
        if type(dma) is not list or not all(is_int(c) and c >= 0 for c in dma):
            errs.append(f"{name}: dma_channels lista de inteiros >=0")
            dma = []
        if len(set(dma)) != len(dma):
            errs.append(f"{name}: canal DMA duplicado no barramento")
        for c in dma:
            if c in dma_all:
                errs.append(f"canal DMA {c} duplicado: {dma_all[c]} x {name}")
            dma_all[c] = name
        devs = b["devices"]
        if type(devs) is not list:
            errs.append(f"{name}: devices deve ser lista")
            continue
        addrs = {}
        for d in devs:
            if type(d) is not dict or set(d) != DEVICE_KEYS:
                errs.append(f"{name}: device chaves {sorted(DEVICE_KEYS)}")
                continue
            reg_name(d["name"], "device")
            if not (type(d["compatible"]) is str
                    and COMPATIBLE_RE.fullmatch(d["compatible"])):
                errs.append(f"{d['name']}: compatible 'vendor,part' "
                            "(uma virgula, lados nao-vazios, minusculas)")
            addr = d["addr"]
            if not is_int(addr):
                errs.append(f"{d['name']}: addr inteiro")
                continue
            if bits == 7 and not (0x08 <= addr <= 0x77):
                errs.append(f"{d['name']}: addr 7-bit fora de 0x08..0x77 "
                            "(faixas reservadas 0x00-0x07/0x78-0x7f)")
            if bits == 10 and not (0x000 <= addr <= 0x3FF):
                errs.append(f"{d['name']}: addr 10-bit fora de 0x000..0x3ff")
            if addr in addrs:
                errs.append(f"{name}: addr {addr:#x} duplicado "
                            f"({addrs[addr]} x {d['name']})")
            addrs[addr] = d["name"]

    spans.sort()
    for (a0, a1, an), (b0, _b1, bn) in zip(spans, spans[1:]):
        if b0 < a1:
            errs.append(f"reg: overlap {an} x {bn}")
    return errs


def main(argv):
    if len(argv) != 2:
        print("uso: check_i2c.py <descritor.json>")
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
    print("PASS barramentos I2C consistentes (NAO-FLASHABLE, HW=0)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
