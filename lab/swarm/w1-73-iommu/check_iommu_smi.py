#!/usr/bin/env python3
"""Checker fail-closed de topologia IOMMU/SMI (lane w1-73-iommu, Linux 7.3).

NAO-FLASHABLE, HW=0, authorizes=false. Valida um descritor JSON sintetico
de topologia (SMI common, LARBs/portas, consumidores via specifier tipo
`iommus`, janela IOVA e regioes reservadas). Nao afirma fatos de hardware
MT6899/rodin: ids, enderecos e limites sao os declarados no descritor e
conferidos apenas quanto a consistencia interna. Qualquer duvida de tipo,
campo ausente/desconhecido ou regra violada => FAIL (fail-closed).
"""
import json
import sys

TOP_KEYS = {"lane", "kernel", "flashable", "authorizes", "hw_evidence",
            "address_bits", "smi_commons", "larbs", "consumers", "reserved"}
MODES = {"translated"}  # bypass/identity proibidos: consumidor sem traducao nao passa


def is_int(x):
    return type(x) is int  # bool e subclasse de int: rejeitado aqui


def is_name(x):
    return type(x) is str and bool(x.strip())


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
    if doc["lane"] != "w1-73-iommu":
        errs.append("lane != w1-73-iommu")
    if doc["kernel"] != "7.3":
        errs.append("kernel != 7.3")
    if doc["flashable"] is not False:
        errs.append("flashable deve ser false (bool)")
    if doc["authorizes"] is not False:
        errs.append("authorizes deve ser false (bool)")
    if not is_int(doc["hw_evidence"]) or doc["hw_evidence"] != 0:
        errs.append("hw_evidence deve ser inteiro 0")
    bits = doc["address_bits"]
    if not is_int(bits) or not (32 <= bits <= 48):
        errs.append("address_bits inteiro em [32,48]")
        bits = None

    names = set()

    def reg_name(n, where):
        if not is_name(n):
            errs.append(f"{where}: nome vazio/invalido")
        elif n in names:
            errs.append(f"{where}: nome duplicado {n}")
        else:
            names.add(n)

    # --- SMI commons + LARBs: ids/nomes unicos, regs sem overlap, IRQ unica
    spans, irqs, larb_ports = [], {}, {}
    for kind in ("smi_commons", "larbs"):
        if type(doc[kind]) is not list:
            errs.append(f"{kind} deve ser lista")
            doc = {**doc, kind: []}
    if not doc["larbs"]:
        errs.append("larbs vazio: topologia sem LARB nao passa")
    for c in doc["smi_commons"]:
        if type(c) is not dict or set(c) != {"name", "reg"}:
            errs.append("smi_common: chaves devem ser {name,reg}")
            continue
        reg_name(c["name"], "smi_common")
        s = check_reg(c["reg"], c["name"], errs)
        if s:
            spans.append((*s, c["name"]))
    for l in doc["larbs"]:
        if type(l) is not dict or set(l) != {"name", "id", "reg", "ports", "irq"}:
            errs.append("larb: chaves devem ser {name,id,reg,ports,irq}")
            continue
        reg_name(l["name"], "larb")
        if not is_int(l["id"]) or l["id"] < 0:
            errs.append(f"{l['name']}: id inteiro >=0")
        elif l["id"] in larb_ports:
            errs.append(f"larb id duplicado: {l['id']}")
        ports = l["ports"]
        if type(ports) is not list or not ports or not all(is_int(p) and p >= 0 for p in ports):
            errs.append(f"{l['name']}: ports lista nao-vazia de inteiros >=0")
            ports = []
        if len(set(ports)) != len(ports):
            errs.append(f"{l['name']}: porta duplicada")
        if is_int(l["id"]):
            larb_ports.setdefault(l["id"], set(ports))
        if not is_int(l["irq"]) or l["irq"] <= 0:
            errs.append(f"{l['name']}: irq inteiro >0")
        elif l["irq"] in irqs:
            errs.append(f"irq duplicada: {l['irq']} ({irqs[l['irq']]} x {l['name']})")
        else:
            irqs[l["irq"]] = l["name"]
        s = check_reg(l["reg"], l["name"], errs)
        if s:
            spans.append((*s, l["name"]))
    overlaps(spans, errs, "reg")

    # --- Reservadas
    rspans = []
    if type(doc["reserved"]) is not list:
        errs.append("reserved deve ser lista")
        doc = {**doc, "reserved": []}
    for r in doc["reserved"]:
        if type(r) is not dict or set(r) != {"name", "base", "size"}:
            errs.append("reserved: chaves devem ser {name,base,size}")
            continue
        reg_name(r["name"], "reserved")
        if not (is_int(r["base"]) and is_int(r["size"])) or r["base"] < 0 or r["size"] <= 0:
            errs.append(f"{r['name']}: base>=0 size>0 inteiros")
            continue
        rspans.append((r["base"], r["base"] + r["size"], r["name"]))
    overlaps(rspans, errs, "reserved")

    # --- Consumidores: specifier iommus valido/unico, traduzido, IOVA sadio
    if type(doc["consumers"]) is not list:
        errs.append("consumers deve ser lista")
        doc = {**doc, "consumers": []}
    used = {}
    for c in doc["consumers"]:
        if type(c) is not dict or set(c) != {"name", "iommus", "mode", "iova"}:
            errs.append("consumer: chaves devem ser {name,iommus,mode,iova}")
            continue
        reg_name(c["name"], "consumer")
        if c["mode"] not in MODES:
            errs.append(f"{c['name']}: mode {c['mode']!r} proibido (so translated)")
        specs = c["iommus"]
        if type(specs) is not list or not specs:
            errs.append(f"{c['name']}: iommus vazio (consumidor sem IOMMU)")
            specs = []
        for sp in specs:
            if type(sp) is not dict or set(sp) != {"larb", "port"} or not (
                    is_int(sp.get("larb")) and is_int(sp.get("port"))):
                errs.append(f"{c['name']}: specifier deve ser {{larb,port}} inteiros")
                continue
            if sp["larb"] not in larb_ports:
                errs.append(f"{c['name']}: larb desconhecido {sp['larb']}")
            elif sp["port"] not in larb_ports[sp["larb"]]:
                errs.append(f"{c['name']}: porta {sp['port']} nao existe no larb {sp['larb']}")
            key = (sp["larb"], sp["port"])
            if key in used:
                errs.append(f"specifier duplicado {key}: {used[key]} x {c['name']}")
            used[key] = c["name"]
        io = c["iova"]
        if type(io) is not dict or set(io) != {"base", "size"} or not (
                is_int(io.get("base")) and is_int(io.get("size"))):
            errs.append(f"{c['name']}: iova deve ser {{base,size}} inteiros")
            continue
        if io["base"] < 0 or io["size"] <= 0 or io["base"] % 0x1000:
            errs.append(f"{c['name']}: iova base alinhada >=0, size>0")
        if io["size"] & (io["size"] - 1):
            errs.append(f"{c['name']}: iova size nao e potencia de dois")
        if bits and io["base"] + io["size"] > (1 << bits):
            errs.append(f"{c['name']}: iova excede address_bits={bits}")
        for r0, r1, rn in rspans:
            if io["base"] < r1 and r0 < io["base"] + io["size"]:
                errs.append(f"{c['name']}: iova sobrepoe reservada {rn}")
    return errs


def main(argv):
    if len(argv) != 2:
        print("uso: check_iommu_smi.py <descritor.json>")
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
    print("PASS topologia IOMMU/SMI consistente (NAO-FLASHABLE, HW=0)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
