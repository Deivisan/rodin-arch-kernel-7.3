#!/usr/bin/env python3
"""Checker fail-closed de topologia mailbox/IPI (lane w1-73-mailbox, Linux 7.3).

NAO-FLASHABLE, HW=0, authorizes=false. Valida um descritor JSON sintetico
de mailbox: controladores (reg/IRQ/canais/slot/FIFO), processadores remotos
declarados, regioes de memoria compartilhada e clientes (canal exclusivo,
direcao, tamanho de mensagem, fila, metodo tx_done/timeout/ack e orcamento
de shmem). Nao afirma fatos de hardware MT6899/rodin: nomes, enderecos,
IRQs e limites sao os declarados no descritor e conferidos apenas quanto
a consistencia interna. Qualquer duvida de tipo, campo ausente/desconhecido
ou regra violada => FAIL (fail-closed).
"""
import json
import sys

TOP_KEYS = {"lane", "kernel", "flashable", "authorizes", "hw_evidence",
            "remotes", "controllers", "shmem", "clients"}
DIRECTIONS = {"tx", "rx", "both"}
TX_DONE = {"ack", "irq", "poll", "none"}


def is_int(x):
    return type(x) is int  # bool e subclasse de int: rejeitado aqui


def is_name(x):
    return type(x) is str and bool(x.strip())


def is_pow2(x):
    return is_int(x) and x > 0 and not (x & (x - 1))


def check_reg(reg, where, errs):
    if not (type(reg) is list and len(reg) == 2 and all(is_int(v) for v in reg)):
        errs.append(f"{where}: reg deve ser [base,size] inteiros")
        return None
    base, size = reg
    if base < 0 or size <= 0:
        errs.append(f"{where}: reg base>=0 e size>0")
        return None
    if base % 0x1000 or size % 0x1000:
        errs.append(f"{where}: reg desalinhado de pagina (4K)")
        return None
    return (base, base + size)


def overlaps(spans, errs, label):
    spans = sorted(spans)
    for (a0, a1, an), (b0, b1, bn) in zip(spans, spans[1:]):
        if b0 < a1:
            errs.append(f"{label}: overlap {an} x {bn}")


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
    if doc["lane"] != "w1-73-mailbox":
        errs.append("lane != w1-73-mailbox")
    if doc["kernel"] != "7.3":
        errs.append("kernel != 7.3")
    if doc["flashable"] is not False:
        errs.append("flashable deve ser false (bool)")
    if doc["authorizes"] is not False:
        errs.append("authorizes deve ser false (bool)")
    if not is_int(doc["hw_evidence"]) or doc["hw_evidence"] != 0:
        errs.append("hw_evidence deve ser inteiro 0")

    names = set()

    def reg_name(n, where):
        if not is_name(n):
            errs.append(f"{where}: nome vazio/invalido")
            return False
        if n in names:
            errs.append(f"{where}: nome duplicado {n}")
            return False
        names.add(n)
        return True

    for kind in ("remotes", "controllers", "shmem", "clients"):
        if type(doc[kind]) is not list:
            errs.append(f"{kind} deve ser lista")
            doc = {**doc, kind: []}

    # --- Remotos declarados
    remotes = set()
    if not doc["remotes"]:
        errs.append("remotes vazio: mailbox sem peer nao passa")
    for r in doc["remotes"]:
        if reg_name(r, "remote"):
            remotes.add(r)

    # --- Controladores: reg/IRQ unicos, canais/slot/FIFO sadios
    spans, irqs, controllers = [], {}, {}
    if not doc["controllers"]:
        errs.append("controllers vazio: topologia sem controlador nao passa")
    for c in doc["controllers"]:
        if type(c) is not dict or set(c) != {"name", "reg", "irq",
                                             "num_channels", "slot_size",
                                             "fifo_depth"}:
            errs.append("controller: chaves devem ser "
                        "{name,reg,irq,num_channels,slot_size,fifo_depth}")
            continue
        reg_name(c["name"], "controller")
        if is_name(c["name"]):
            controllers[c["name"]] = c
        if not is_int(c["irq"]) or c["irq"] <= 0:
            errs.append(f"{c['name']}: irq inteiro >0")
        elif c["irq"] in irqs:
            errs.append(f"irq duplicada: {c['irq']} ({irqs[c['irq']]} x {c['name']})")
        else:
            irqs[c["irq"]] = c["name"]
        if not is_int(c["num_channels"]) or not (1 <= c["num_channels"] <= 64):
            errs.append(f"{c['name']}: num_channels inteiro em [1,64]")
        if not is_pow2(c["slot_size"]) or not (4 <= c["slot_size"] <= 256):
            errs.append(f"{c['name']}: slot_size potencia de dois em [4,256]")
        if not is_pow2(c["fifo_depth"]) or not (1 <= c["fifo_depth"] <= 64):
            errs.append(f"{c['name']}: fifo_depth potencia de dois em [1,64]")
        s = check_reg(c["reg"], c["name"], errs)
        if s:
            spans.append((*s, c["name"]))

    # --- Shmem: alinhada, sem overlap entre si nem com regs de controlador
    shmem = {}
    for r in doc["shmem"]:
        if type(r) is not dict or set(r) != {"name", "base", "size"}:
            errs.append("shmem: chaves devem ser {name,base,size}")
            continue
        reg_name(r["name"], "shmem")
        if not (is_int(r["base"]) and is_int(r["size"])) or r["base"] < 0 or r["size"] <= 0:
            errs.append(f"{r['name']}: base>=0 size>0 inteiros")
            continue
        if r["base"] % 0x1000 or r["size"] % 0x1000:
            errs.append(f"{r['name']}: shmem desalinhada de pagina (4K)")
            continue
        if is_name(r["name"]):
            shmem[r["name"]] = r
        spans.append((r["base"], r["base"] + r["size"], r["name"]))
    overlaps(spans, errs, "reg/shmem")

    # --- Clientes: canal exclusivo, peer/direcao/tx_done coerentes, orcamento
    if not doc["clients"]:
        errs.append("clients vazio: mailbox sem cliente nao passa")
    used, shmem_used = {}, {}
    for c in doc["clients"]:
        if type(c) is not dict or set(c) != {"name", "controller", "channel",
                                             "peer", "direction", "msg_size",
                                             "queue_depth", "tx_done",
                                             "timeout_ms", "ack_required",
                                             "shmem"}:
            errs.append("client: chaves devem ser {name,controller,channel,"
                        "peer,direction,msg_size,queue_depth,tx_done,"
                        "timeout_ms,ack_required,shmem}")
            continue
        reg_name(c["name"], "client")
        ctrl = controllers.get(c["controller"]) if is_name(c["controller"]) else None
        if ctrl is None:
            errs.append(f"{c['name']}: controlador desconhecido {c['controller']!r}")
        if not is_int(c["channel"]) or c["channel"] < 0:
            errs.append(f"{c['name']}: channel inteiro >=0")
        elif ctrl is not None and is_int(ctrl["num_channels"]) \
                and c["channel"] >= ctrl["num_channels"]:
            errs.append(f"{c['name']}: canal {c['channel']} fora de "
                        f"[0,{ctrl['num_channels']}) em {ctrl['name']}")
        if ctrl is not None and is_int(c["channel"]):
            key = (ctrl["name"], c["channel"])
            if key in used:
                errs.append(f"canal duplicado {key}: {used[key]} x {c['name']} "
                            "(canal de mailbox e exclusivo)")
            used[key] = c["name"]
        if not is_name(c["peer"]) or c["peer"] not in remotes:
            errs.append(f"{c['name']}: peer nao declarado {c['peer']!r}")
        if c["direction"] not in DIRECTIONS:
            errs.append(f"{c['name']}: direction {c['direction']!r} invalida")
        if c["tx_done"] not in TX_DONE:
            errs.append(f"{c['name']}: tx_done {c['tx_done']!r} invalido")
        if type(c["ack_required"]) is not bool:
            errs.append(f"{c['name']}: ack_required deve ser bool")
        if not is_int(c["timeout_ms"]) or c["timeout_ms"] < 0:
            errs.append(f"{c['name']}: timeout_ms inteiro >=0")
        # Coerencia direcao x tx_done/timeout/ack: rx nao transmite, logo
        # nao tem tx_done, timeout nem ack; tx/both exige metodo, timeout
        # positivo e ack_required exatamente quando tx_done == ack.
        if c["direction"] == "rx":
            if c["tx_done"] != "none":
                errs.append(f"{c['name']}: cliente rx com tx_done != none")
            if is_int(c["timeout_ms"]) and c["timeout_ms"] != 0:
                errs.append(f"{c['name']}: cliente rx com timeout_ms != 0")
            if c["ack_required"] is not False:
                errs.append(f"{c['name']}: cliente rx com ack_required != false")
        elif c["direction"] in ("tx", "both"):
            if c["tx_done"] == "none":
                errs.append(f"{c['name']}: cliente tx/both sem metodo tx_done")
            if is_int(c["timeout_ms"]) and not (1 <= c["timeout_ms"] <= 5000):
                errs.append(f"{c['name']}: timeout_ms de tx em [1,5000]")
            if type(c["ack_required"]) is bool \
                    and c["ack_required"] is not (c["tx_done"] == "ack"):
                errs.append(f"{c['name']}: ack_required incoerente com "
                            f"tx_done={c['tx_done']!r}")
        if not is_int(c["msg_size"]) or c["msg_size"] < 4 or c["msg_size"] % 4:
            errs.append(f"{c['name']}: msg_size multiplo de 4 e >=4")
        elif ctrl is not None and is_pow2(ctrl["slot_size"]) \
                and c["msg_size"] > ctrl["slot_size"]:
            errs.append(f"{c['name']}: msg_size {c['msg_size']} excede "
                        f"slot_size {ctrl['slot_size']} de {ctrl['name']}")
        if not is_pow2(c["queue_depth"]) or not (1 <= c["queue_depth"] <= 64):
            errs.append(f"{c['name']}: queue_depth potencia de dois em [1,64]")
        elif ctrl is not None and is_pow2(ctrl["fifo_depth"]) \
                and c["queue_depth"] > ctrl["fifo_depth"]:
            errs.append(f"{c['name']}: queue_depth {c['queue_depth']} excede "
                        f"fifo_depth {ctrl['fifo_depth']} de {ctrl['name']}")
        if c["shmem"] is not None:
            region = shmem.get(c["shmem"]) if is_name(c["shmem"]) else None
            if region is None:
                errs.append(f"{c['name']}: shmem desconhecida {c['shmem']!r}")
            elif is_int(c["msg_size"]) and is_int(c["queue_depth"]):
                need = c["msg_size"] * c["queue_depth"]
                shmem_used[region["name"]] = shmem_used.get(region["name"], 0) + need
                if need > region["size"]:
                    errs.append(f"{c['name']}: msg_size*queue_depth={need} "
                                f"excede shmem {region['name']} ({region['size']})")
    # Orcamento agregado: clientes que cabem sozinhos podem estourar juntos.
    for name, total in shmem_used.items():
        if total > shmem[name]["size"]:
            errs.append(f"shmem {name}: uso agregado {total} excede "
                        f"tamanho {shmem[name]['size']}")
    return errs


def main(argv):
    if len(argv) != 2:
        print("uso: check_mailbox.py <descritor.json>")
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
    print("PASS topologia mailbox consistente (NAO-FLASHABLE, HW=0)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
