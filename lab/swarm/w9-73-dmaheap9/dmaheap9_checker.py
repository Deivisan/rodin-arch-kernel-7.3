#!/usr/bin/env python3
"""Checker fail-closed dma-buf heaps (lane w9-73-dmaheap9, Linux 7.3).

NAO-FLASHABLE, HW=0, authorizes=false, IOMMU/GIC sem ITS.

Eixo NOVO: nenhuma lane docs/swarm/*dma*/*ion*/*heap* existia; lanes
dma anteriores sao APDMA/UART e iommu e topologia/ciclo de dominio.
Aqui o contrato e alocacao dma-buf heap (system/CMA) compartilhada
entre camera/display/GPU: heap compativel com contiguidade exigida,
tamanho de pool so com fonte (sem fonte => null, nunca inventado),
ION legado proibido, e fence dma_fence: sync(cacheavel)->signal do
produtor->wait so de quem recebeu share->free, sem vazamento.

Descritor/fixtures sinteticos: nenhum tamanho/alinhamento aqui e fato
do MT6899/rodin. Duvida de tipo/chave/regra => FAIL (fail-closed).
"""
import json
import sys

TOP = {"lane", "kernel", "flashable", "authorizes", "hw_evidence",
       "its_present", "msi_via_iommu", "heaps", "consumers", "operations"}
HEAP = {"name", "kind", "size_bytes", "source", "contiguous", "cacheable"}
CONSUMER = {"name", "heap", "needs_contiguous", "iommu_mapped"}
OPS = {
    "alloc": {"op", "id", "consumer", "heap", "size_bytes", "alignment"},
    "share": {"op", "id", "to"},
    "sync": {"op", "id", "direction"},
    "signal": {"op", "id", "producer"},
    "wait": {"op", "id", "consumer"},
    "free": {"op", "id"},
}
KINDS = {"system", "cma"}  # ion: legado, proibido em 7.3
REQUIRED_CONSUMERS = {"camera", "display", "gpu"}
DIRECTIONS = {"to_device", "from_device", "bidirectional"}


def is_int(x):
    return type(x) is int  # bool rejeitado


def is_name(x):
    return type(x) is str and bool(x.strip()) and x == x.strip()


def exact(obj, keys, where, errs):
    if type(obj) is not dict:
        errs.append(f"{where}: deve ser objeto")
        return False
    if set(obj) != keys:
        errs.append(f"{where}: chaves {sorted(set(obj))} != {sorted(keys)}")
        return False
    return True


def check(doc):
    errs = []
    if type(doc) is not dict or not doc:
        return ["documento vazio ou nao-objeto"]
    if set(doc) != TOP:
        errs.append(f"chaves topo {sorted(set(doc))} != {sorted(TOP)}")
        if TOP - set(doc):
            return errs
    if doc.get("lane") != "w9-73-dmaheap9":
        errs.append("lane != w9-73-dmaheap9")
    if doc.get("kernel") != "7.3":
        errs.append("kernel != 7.3")
    if doc.get("flashable") is not False:
        errs.append("flashable deve ser false (bool)")
    if doc.get("authorizes") is not False:
        errs.append("authorizes deve ser false (bool)")
    if not is_int(doc.get("hw_evidence")) or doc["hw_evidence"] != 0:
        errs.append("hw_evidence deve ser inteiro 0")
    if doc.get("its_present") is not False:
        errs.append("its_present deve ser false (IOMMU/GIC sem ITS)")
    if doc.get("msi_via_iommu") is not False:
        errs.append("msi_via_iommu deve ser false (sem ITS)")

    heaps = {}
    raw = doc.get("heaps")
    if type(raw) is not list or not raw:
        errs.append("heaps deve ser lista nao-vazia")
        raw = []
    for i, h in enumerate(raw):
        w = f"heaps[{i}]"
        if not exact(h, HEAP, w, errs):
            continue
        if not is_name(h["name"]):
            errs.append(f"{w}: nome invalido")
            continue
        if h["name"] in heaps:
            errs.append(f"{w}: heap duplicado {h['name']}")
            continue
        if h["kind"] not in KINDS:
            errs.append(f"{w}: kind {h['kind']!r} fora de system/cma (ion proibido)")
            continue
        if type(h["contiguous"]) is not bool or type(h["cacheable"]) is not bool:
            errs.append(f"{w}: contiguous/cacheable devem ser bool")
            continue
        # system nao garante contiguidade fisica; CMA garante por definicao.
        if h["kind"] == "cma" and h["contiguous"] is not True:
            errs.append(f"{w}: heap cma deve ser contiguous=true")
        if h["kind"] == "system" and h["contiguous"] is not False:
            errs.append(f"{w}: heap system nao pode prometer contiguous")
        # Tamanho sem fonte e invencao: sem fonte => null obrigatorio.
        if h["source"] is None:
            if h["size_bytes"] is not None:
                errs.append(f"{w}: size_bytes sem source deve ser null")
        elif is_name(h["source"]):
            if not is_int(h["size_bytes"]) or h["size_bytes"] <= 0:
                errs.append(f"{w}: com source, size_bytes inteiro >0")
            elif h["size_bytes"] % 4096:
                errs.append(f"{w}: size_bytes desalinhado de 4096")
        else:
            errs.append(f"{w}: source deve ser null ou string nao-vazia")
        if h["kind"] == "system" and h["size_bytes"] is not None:
            errs.append(f"{w}: system heap nao tem pool fixo (size null)")
        heaps[h["name"]] = h
    kinds = {h["kind"] for h in heaps.values()}
    if heaps and kinds != KINDS:
        errs.append("contrato exige heap system E heap cma")

    consumers = {}
    raw = doc.get("consumers")
    if type(raw) is not list or not raw:
        errs.append("consumers deve ser lista nao-vazia")
        raw = []
    for i, c in enumerate(raw):
        w = f"consumers[{i}]"
        if not exact(c, CONSUMER, w, errs):
            continue
        if c["name"] not in REQUIRED_CONSUMERS:
            errs.append(f"{w}: consumidor {c['name']!r} fora de camera/display/gpu")
            continue
        if c["name"] in consumers:
            errs.append(f"{w}: consumidor duplicado {c['name']}")
            continue
        if type(c["needs_contiguous"]) is not bool or type(c["iommu_mapped"]) is not bool:
            errs.append(f"{w}: needs_contiguous/iommu_mapped devem ser bool")
            continue
        heap = heaps.get(c["heap"])
        if heap is None:
            errs.append(f"{w}: heap inexistente {c['heap']!r}")
            continue
        if c["needs_contiguous"] and not heap["contiguous"]:
            errs.append(f"{w}: needs_contiguous exige heap cma, nao {heap['kind']}")
        consumers[c["name"]] = c
    if consumers and set(consumers) != REQUIRED_CONSUMERS:
        errs.append(f"consumidores devem ser exatamente {sorted(REQUIRED_CONSUMERS)}")

    live = {}       # id -> estado da alocacao/fence
    seen_ids = set()
    used = {name: 0 for name in heaps}  # bytes vivos por heap c/ tamanho
    raw = doc.get("operations")
    if type(raw) is not list or not raw:
        errs.append("operations deve ser lista nao-vazia")
        raw = []
    for i, op in enumerate(raw):
        w = f"operations[{i}]"
        if type(op) is not dict or op.get("op") not in OPS:
            errs.append(f"{w}: op desconhecida {op.get('op') if type(op) is dict else op!r}")
            continue
        if not exact(op, OPS[op["op"]], w, errs):
            continue
        kind, oid = op["op"], op["id"]
        if not is_name(oid):
            errs.append(f"{w}: id invalido")
            continue
        if kind == "alloc":
            if oid in seen_ids:
                errs.append(f"{w}: id de alocacao reutilizado {oid}")
                continue
            seen_ids.add(oid)
            cons, heap = consumers.get(op["consumer"]), heaps.get(op["heap"])
            if cons is None:
                errs.append(f"{w}: consumidor inexistente {op['consumer']!r}")
                continue
            if heap is None:
                errs.append(f"{w}: heap inexistente {op['heap']!r}")
                continue
            if op["heap"] != cons["heap"]:
                errs.append(f"{w}: alloc fora do heap contratado do consumidor")
            if not is_int(op["size_bytes"]) or op["size_bytes"] <= 0:
                errs.append(f"{w}: size_bytes inteiro >0")
                continue
            al = op["alignment"]
            if not is_int(al) or al < 4096 or al > 2 * 1024 * 1024 or al & (al - 1):
                errs.append(f"{w}: alignment potencia de 2 em [4096,2MiB]")
                continue
            if op["size_bytes"] % al:
                errs.append(f"{w}: size_bytes desalinhado do alignment")
            if heap["size_bytes"] is not None:
                if used[heap["name"]] + op["size_bytes"] > heap["size_bytes"]:
                    errs.append(f"{w}: alocacoes vivas excedem pool com fonte")
                used[heap["name"]] += op["size_bytes"]
            live[oid] = {"owner": op["consumer"], "heap": heap,
                         "size": op["size_bytes"], "shared": set(),
                         "synced": False, "signaled": False, "waited": False}
            continue
        st = live.get(oid)
        if st is None:
            errs.append(f"{w}: {kind} sobre id nao-vivo {oid}")
            continue
        if kind == "share":
            if op["to"] not in consumers:
                errs.append(f"{w}: share p/ consumidor inexistente")
            elif op["to"] == st["owner"]:
                errs.append(f"{w}: share para o proprio dono")
            elif op["to"] in st["shared"]:
                errs.append(f"{w}: share duplicado")
            elif st["signaled"]:
                errs.append(f"{w}: share apos signal (fence ja fechou)")
            else:
                st["shared"].add(op["to"])
        elif kind == "sync":
            if op["direction"] not in DIRECTIONS:
                errs.append(f"{w}: direction invalida")
            elif st["signaled"]:
                errs.append(f"{w}: sync apos signal")
            else:
                st["synced"] = True
        elif kind == "signal":
            if op["producer"] != st["owner"]:
                errs.append(f"{w}: signal so pelo produtor/dono")
            elif st["signaled"]:
                errs.append(f"{w}: signal duplicado")
            elif st["heap"]["cacheable"] and not st["synced"]:
                errs.append(f"{w}: heap cacheavel exige sync antes do signal")
            else:
                st["signaled"] = True
        elif kind == "wait":
            if not st["signaled"]:
                errs.append(f"{w}: wait antes do signal")
            elif op["consumer"] != st["owner"] and op["consumer"] not in st["shared"]:
                errs.append(f"{w}: wait sem share previo")
            else:
                st["waited"] = True
        elif kind == "free":
            if not st["signaled"]:
                errs.append(f"{w}: free antes do signal (produtor ainda escreve)")
            elif st["shared"] and not st["waited"]:
                errs.append(f"{w}: free com share sem wait do consumidor")
            else:
                if st["heap"]["size_bytes"] is not None:
                    used[st["heap"]["name"]] -= st["size"]
                del live[oid]
    if live:
        errs.append(f"vazamento: alocacoes/fences vivos ao fim {sorted(live)}")
    if raw and not seen_ids:
        errs.append("nenhuma alocacao no contrato")
    return errs


def main(argv):
    if len(argv) != 2:
        print("uso: dmaheap9_checker.py <descritor.json>", file=sys.stderr)
        return 2
    try:
        with open(argv[1], encoding="utf-8") as fh:
            doc = json.load(fh)
    except (OSError, ValueError) as exc:
        print(f"FAIL leitura: {exc}")
        return 1
    errs = check(doc)
    for e in errs:
        print(f"FAIL {e}")
    print("PASS" if not errs else f"FAIL {len(errs)} erro(s)")
    return 0 if not errs else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
