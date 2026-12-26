#!/usr/bin/env python3
"""Checker fail-closed do ciclo de vida IOMMU (lane w8-73-iommu8, Linux 7.3).

NAO-FLASHABLE, HW=0, authorizes=false, GIC sem ITS.

Eixo (novo vs. lanes iommu anteriores, que cobriram topologia
LARB/porta/consumidor, fault/IOVA por consumidor, banks/gates e a
transicao temporal G2->G3->G4): o *ciclo de vida* de dominio/grupo --
attach -> map -> sync -> unmap -> invalidate(TLB) -> detach -- mais o
regime de traducao (stage/ASID/granule/page_sizes) e o isolamento
(device em um unico grupo, um grupo por dominio). Um descritor que
mapeia sem attach, remapeia IOVA sem invalidar a TLB, desanexa com
mapping vivo ou vaza attach/mapping no fim reprova, mesmo que a
topologia estatica esteja perfeita.

Descritor e fixtures sao sinteticos: nenhum ASID, granule, endereco ou
limite aqui e fato do MT6899/rodin. Qualquer duvida de tipo, chave
ausente/desconhecida ou regra violada => FAIL (fail-closed).
"""
import json
import sys

TOP_KEYS = {"lane", "kernel", "flashable", "authorizes", "hw_evidence",
            "its_present", "msi_via_iommu", "domains", "groups", "operations"}
DOMAIN_KEYS = {"name", "asid", "stage", "granule", "page_sizes", "iova_bits"}
GROUP_KEYS = {"name", "id", "domain", "devices"}
OP_KEYS = {
    "attach": {"op", "group"},
    "detach": {"op", "group"},
    "map": {"op", "domain", "va", "size", "prot"},
    "unmap": {"op", "domain", "va", "size"},
    "invalidate": {"op", "domain", "va", "size"},
    "sync": {"op", "domain", "va", "size", "direction"},
}
GRANULES = {4096, 16384, 65536}
PROTS = {"r", "w", "rw"}  # DMA executavel (x) proibido
DIRECTIONS = {"to_device", "from_device", "bidirectional"}


def is_int(x):
    return type(x) is int  # bool e subclasse de int: rejeitado


def is_name(x):
    return type(x) is str and bool(x.strip()) and x == x.strip()


def is_pow2(x):
    return is_int(x) and x > 0 and (x & (x - 1)) == 0


def exact_keys(obj, keys, where, errs):
    if type(obj) is not dict:
        errs.append(f"{where}: deve ser objeto")
        return False
    if set(obj) != keys:
        errs.append(f"{where}: chaves {sorted(set(obj))} != {sorted(keys)}")
        return False
    return True


def check_range(op, dom, where, errs):
    """Valida va/size contra granule/iova_bits do dominio. Retorna (va,size)|None."""
    va, size = op["va"], op["size"]
    if not is_int(va) or not is_int(size):
        errs.append(f"{where}: va/size devem ser inteiros (bool/str reprovam)")
        return None
    if va < 0 or size <= 0:
        errs.append(f"{where}: va>=0 e size>0")
        return None
    if va % dom["granule"] or size % dom["granule"]:
        errs.append(f"{where}: va/size desalinhados do granule {dom['granule']}")
        return None
    if va + size > (1 << dom["iova_bits"]):
        errs.append(f"{where}: va+size excede 2^iova_bits")
        return None
    return (va, size)


def overlaps(a, b):
    return a[0] < b[0] + b[1] and b[0] < a[0] + a[1]


def check(doc):
    errs = []
    if type(doc) is not dict or not doc:
        return ["documento vazio ou nao-objeto"]
    if set(doc) != TOP_KEYS:
        errs.append(f"chaves topo {sorted(set(doc))} != {sorted(TOP_KEYS)}")
        if TOP_KEYS - set(doc):
            return errs  # sem as chaves, nao ha o que julgar com seguranca
    if doc.get("lane") != "w8-73-iommu8":
        errs.append("lane != w8-73-iommu8")
    if doc.get("kernel") != "7.3":
        errs.append("kernel != 7.3")
    if doc.get("flashable") is not False:
        errs.append("flashable deve ser false (bool)")
    if doc.get("authorizes") is not False:
        errs.append("authorizes deve ser false (bool)")
    if not is_int(doc.get("hw_evidence")) or doc["hw_evidence"] != 0:
        errs.append("hw_evidence deve ser inteiro 0")
    # GIC sem ITS: nao existe traducao de MSI via IOMMU/ITS neste alvo.
    if doc.get("its_present") is not False:
        errs.append("its_present deve ser false (GIC sem ITS)")
    if doc.get("msi_via_iommu") is not False:
        errs.append("msi_via_iommu deve ser false (GIC sem ITS)")

    domains = {}
    asids = set()
    raw_domains = doc.get("domains")
    if type(raw_domains) is not list or not raw_domains:
        errs.append("domains deve ser lista nao-vazia")
        raw_domains = []
    for i, d in enumerate(raw_domains):
        where = f"domains[{i}]"
        if not exact_keys(d, DOMAIN_KEYS, where, errs):
            continue
        if not is_name(d["name"]):
            errs.append(f"{where}: nome invalido")
            continue
        if d["name"] in domains:
            errs.append(f"{where}: dominio duplicado {d['name']}")
            continue
        if not is_int(d["asid"]) or not (1 <= d["asid"] <= 255):
            errs.append(f"{where}: asid inteiro em [1,255] (0 reservado)")
        elif d["asid"] in asids:
            errs.append(f"{where}: asid duplicado {d['asid']}")
        else:
            asids.add(d["asid"])
        if not is_int(d["stage"]) or d["stage"] != 1:
            errs.append(f"{where}: stage deve ser 1 (stage2 exige hipervisor)")
        if not is_int(d["granule"]) or d["granule"] not in GRANULES:
            errs.append(f"{where}: granule fora de {sorted(GRANULES)}")
            d = dict(d, granule=4096)  # segue julgando o resto, ja reprovado
        ps = d["page_sizes"]
        if type(ps) is not list or not ps or not all(is_pow2(p) for p in ps):
            errs.append(f"{where}: page_sizes lista nao-vazia de potencias de dois")
        else:
            if ps != sorted(set(ps)):
                errs.append(f"{where}: page_sizes deve ser crescente e unico")
            if d["granule"] not in ps:
                errs.append(f"{where}: page_sizes sem o granule")
            if any(p < d["granule"] or p % d["granule"] for p in ps):
                errs.append(f"{where}: page_size nao multiplo do granule")
        if not is_int(d["iova_bits"]) or not (32 <= d["iova_bits"] <= 48):
            errs.append(f"{where}: iova_bits inteiro em [32,48]")
            d = dict(d, iova_bits=32)
        domains[d["name"]] = d

    groups = {}
    group_ids = set()
    device_owner = {}
    domain_owner = {}
    raw_groups = doc.get("groups")
    if type(raw_groups) is not list or not raw_groups:
        errs.append("groups deve ser lista nao-vazia")
        raw_groups = []
    for i, g in enumerate(raw_groups):
        where = f"groups[{i}]"
        if not exact_keys(g, GROUP_KEYS, where, errs):
            continue
        if not is_name(g["name"]) or g["name"] in groups or g["name"] in domains:
            errs.append(f"{where}: nome invalido/duplicado {g['name']!r}")
            continue
        if not is_int(g["id"]) or g["id"] < 0:
            errs.append(f"{where}: id inteiro >=0")
        elif g["id"] in group_ids:
            errs.append(f"{where}: id de grupo duplicado {g['id']}")
        else:
            group_ids.add(g["id"])
        if not is_name(g["domain"]) or g["domain"] not in domains:
            errs.append(f"{where}: dominio desconhecido {g['domain']!r}")
        elif g["domain"] in domain_owner:
            # Isolamento: dominio compartilhado entre grupos distintos
            # mistura classes de confianca; um grupo por dominio.
            errs.append(f"{where}: dominio {g['domain']} ja usado por "
                        f"{domain_owner[g['domain']]}")
        else:
            domain_owner[g["domain"]] = g["name"]
        devs = g["devices"]
        if type(devs) is not list or not devs or not all(is_name(v) for v in devs):
            errs.append(f"{where}: devices lista nao-vazia de nomes")
        else:
            if len(set(devs)) != len(devs):
                errs.append(f"{where}: device duplicado no grupo")
            for v in devs:
                if v in device_owner:
                    errs.append(f"{where}: device {v} ja esta em "
                                f"{device_owner[v]} (isolamento)")
                elif v in domains or v in groups:
                    errs.append(f"{where}: device {v} colide com dominio/grupo")
                else:
                    device_owner[v] = g["name"]
        groups[g["name"]] = g

    for name in domains:
        if name not in domain_owner:
            errs.append(f"dominio {name} sem grupo (claim morto)")

    ops = doc.get("operations")
    if type(ops) is not list or not ops:
        errs.append("operations deve ser lista nao-vazia")
        ops = []

    attached = set()                    # grupos anexados agora
    ever_attached = set()
    live = {name: [] for name in domains}      # mappings vivos (va,size)
    pending = {name: [] for name in domains}   # unmap aguardando invalidate

    for i, op in enumerate(ops):
        where = f"operations[{i}]"
        if type(op) is not dict or op.get("op") not in OP_KEYS:
            errs.append(f"{where}: op desconhecida {op.get('op')!r}"
                        if type(op) is dict else f"{where}: deve ser objeto")
            continue
        kind = op["op"]
        if not exact_keys(op, OP_KEYS[kind], where, errs):
            continue
        if kind in ("attach", "detach"):
            gname = op["group"]
            if not is_name(gname) or gname not in groups:
                errs.append(f"{where}: grupo desconhecido {gname!r}")
                continue
            dom_name = groups[gname]["domain"]
            if kind == "attach":
                if gname in attached:
                    errs.append(f"{where}: attach duplo de {gname}")
                attached.add(gname)
                ever_attached.add(gname)
            else:
                if gname not in attached:
                    errs.append(f"{where}: detach sem attach de {gname}")
                if dom_name in live and live[dom_name]:
                    errs.append(f"{where}: detach com mapping vivo em {dom_name}")
                if dom_name in pending and pending[dom_name]:
                    errs.append(f"{where}: detach com invalidate pendente "
                                f"em {dom_name}")
                attached.discard(gname)
            continue

        dom_name = op["domain"]
        if not is_name(dom_name) or dom_name not in domains:
            errs.append(f"{where}: dominio desconhecido {dom_name!r}")
            continue
        dom = domains[dom_name]
        rng = check_range(op, dom, where, errs)
        if rng is None:
            continue
        owner = domain_owner.get(dom_name)
        if kind == "map":
            if op["prot"] not in PROTS:
                errs.append(f"{where}: prot {op['prot']!r} fora de "
                            f"{sorted(PROTS)} (x proibido p/ DMA)")
            if owner not in attached:
                errs.append(f"{where}: map sem attach do grupo de {dom_name}")
            if any(overlaps(rng, m) for m in live[dom_name]):
                errs.append(f"{where}: map sobrepoe mapping vivo em {dom_name}")
            if any(overlaps(rng, m) for m in pending[dom_name]):
                errs.append(f"{where}: remap de IOVA sem invalidate da TLB "
                            f"em {dom_name}")
            live[dom_name].append(rng)
        elif kind == "unmap":
            if rng not in live[dom_name]:
                errs.append(f"{where}: unmap sem mapping vivo exato em {dom_name}")
            else:
                live[dom_name].remove(rng)
                pending[dom_name].append(rng)
        elif kind == "invalidate":
            if rng in live[dom_name]:
                errs.append(f"{where}: invalidate de mapping ainda vivo "
                            f"em {dom_name}")
            elif rng not in pending[dom_name]:
                errs.append(f"{where}: invalidate espurio (sem unmap "
                            f"correspondente) em {dom_name}")
            else:
                pending[dom_name].remove(rng)
        elif kind == "sync":
            if op["direction"] not in DIRECTIONS:
                errs.append(f"{where}: direction invalida {op['direction']!r}")
            if rng not in live[dom_name]:
                errs.append(f"{where}: sync sem mapping vivo exato em {dom_name}")

    # Fecho limpo: nada pode vazar para fora do descritor.
    if attached:
        errs.append(f"vazamento: grupos ainda anexados {sorted(attached)}")
    for name in domains:
        if live[name]:
            errs.append(f"vazamento: mappings vivos em {name}: {live[name]}")
        if pending[name]:
            errs.append(f"vazamento: invalidate pendente em {name}: "
                        f"{pending[name]}")
    for gname in groups:
        if gname not in ever_attached:
            errs.append(f"grupo {gname} nunca anexado (claim morto)")
    return errs


def main(argv):
    if len(argv) != 2:
        print("uso: iommu8_checker.py <descritor.json>", file=sys.stderr)
        return 2
    try:
        with open(argv[1], encoding="utf-8") as fh:
            doc = json.load(fh)
    except (OSError, ValueError) as exc:
        print(f"FAIL: nao foi possivel ler descritor: {exc}")
        return 1
    errs = check(doc)
    if errs:
        for e in errs:
            print(f"FAIL: {e}")
        return 1
    print("PASS: ciclo de vida IOMMU consistente (sintetico, HW=0)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
