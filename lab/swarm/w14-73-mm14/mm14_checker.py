#!/usr/bin/env python3
"""Checker fail-closed desenho MM (lane w14-73-mm14, Linux 7.3 rodin/MT6899).

NAO-FLASHABLE, HW=0, authorizes=false. Eixo: RELACAO de desenho entre
pool CMA, ION legado e dma-heaps (system/CMA) -- nao alocacao/fence
(dmaheap9) nem zram/swap (zram9, fora de escopo aqui).

Invariantes duras desta lane:
- page_size_bytes=null e page_size_source=null: tamanho de pagina
  (4K/16K) NAO e afirmado sem fonte primaria; qualquer valor reprova.
- Memoria: dt_total_gib=12 e o total declarado no DT/contexto, NAO e
  medida. free/measured/available sao null e claim_*=false: nenhuma
  alegacao de memoria livre ou medida.
- Tamanhos de regiao/pool null (desenho, sem fonte DTS nesta lane).
- dmaheap-cma e backed_by exatamente um pool cma (backs exclusivo,
  1:1, sem dupla contagem); dmaheap-system nao promete contiguidade
  nem pool; ion-legacy so existe como origem de migrates-to p/ dmaheap,
  nunca backa/feeds/shares-pool.
- Cobertura: todo par (cma,reserved) tem must-not-overlap; todo
  ion-legacy migra; todo dmaheap-cma tem backs de entrada coerente
  com backed_by (relacao e campo dizem a mesma coisa, ou reprova).
Descritor/fixtures sinteticos: nada aqui e fato medido do MT6899.
Duvida de tipo/chave/regra => FAIL (fail-closed).
"""
import json
import re
import sys

TOP = {"lane", "kernel", "soc", "device", "flashable", "authorizes",
       "hw_evidence", "verdict", "page_size_bytes", "page_size_source",
       "memory", "zram_scope", "regions", "relations"}
MEMORY = {"dt_total_gib", "free_bytes", "measured_bytes",
          "available_bytes", "claim_free", "claim_measured"}
REGION = {"name", "kind", "size_bytes", "source", "contiguous",
          "backed_by", "status"}
RELATION = {"from", "to", "kind", "exclusive"}
KINDS = {"cma", "reserved", "ion-legacy", "dmaheap-system", "dmaheap-cma"}
REQUIRED_KINDS = {"cma", "ion-legacy", "dmaheap-system", "dmaheap-cma"}
STATUSES = {"designed", "legacy-migrate", "unknown"}
# Matriz de relacoes permitidas: (from_kind, to_kind, relation_kind).
ALLOWED = {
    ("cma", "dmaheap-cma", "backs"),
    ("ion-legacy", "dmaheap-cma", "migrates-to"),
    ("ion-legacy", "dmaheap-system", "migrates-to"),
    ("cma", "reserved", "must-not-overlap"),
    ("reserved", "cma", "must-not-overlap"),
    ("cma", "cma", "must-not-overlap"),
    ("reserved", "reserved", "must-not-overlap"),
    # shares-pool-with: nenhum triple permitido -- compartilhar pool
    # entre heaps/ION e dupla contagem neste desenho; sempre reprova.
}
REL_KINDS = {"backs", "migrates-to", "must-not-overlap", "shares-pool-with"}
NAME_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")
# Anti-contrabando em texto livre: sem alegacao de memoria livre/medida,
# sem zram (zram9), sem comando de escrita/flash.
FORBIDDEN_TEXT = ("free memory", "memoria livre", "measured", "medido",
                  "zram", "swapon", "mkswap", "fastboot", "flash ")


def is_int(x):
    return type(x) is int  # bool rejeitado


def is_name(x):
    return type(x) is str and bool(NAME_RE.match(x))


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
    for key, want in (("lane", "w14-73-mm14"), ("kernel", "7.3"),
                      ("soc", "MT6899"), ("device", "rodin"),
                      ("verdict", "NO_GO_MM14"),
                      ("zram_scope", "out-of-scope-zram9")):
        if doc.get(key) != want:
            errs.append(f"{key} != {want!r}")
    if doc.get("flashable") is not False:
        errs.append("flashable deve ser false (bool)")
    if doc.get("authorizes") is not False:
        errs.append("authorizes deve ser false (bool)")
    if not is_int(doc.get("hw_evidence")) or doc["hw_evidence"] != 0:
        errs.append("hw_evidence deve ser inteiro 0")
    # Page size: null obrigatorio nesta lane, com ou sem "fonte" alegada.
    if doc.get("page_size_bytes") is not None:
        errs.append("page_size_bytes deve ser null (nao afirmado)")
    if doc.get("page_size_source") is not None:
        errs.append("page_size_source deve ser null (sem fonte primaria)")

    mem = doc.get("memory")
    if exact(mem, MEMORY, "memory", errs):
        if not is_int(mem["dt_total_gib"]) or mem["dt_total_gib"] != 12:
            errs.append("memory.dt_total_gib deve ser inteiro 12 (DT)")
        for key in ("free_bytes", "measured_bytes", "available_bytes"):
            if mem[key] is not None:
                errs.append(f"memory.{key} deve ser null (sem medida)")
        for key in ("claim_free", "claim_measured"):
            if mem[key] is not False:
                errs.append(f"memory.{key} deve ser false (bool)")

    regions = {}
    raw = doc.get("regions")
    if type(raw) is not list or not raw:
        errs.append("regions deve ser lista nao-vazia")
        raw = []
    for i, r in enumerate(raw):
        w = f"regions[{i}]"
        if not exact(r, REGION, w, errs):
            continue
        if not is_name(r["name"]):
            errs.append(f"{w}: nome invalido")
            continue
        if r["name"] in regions:
            errs.append(f"{w}: regiao duplicada {r['name']}")
            continue
        if r["kind"] not in KINDS:
            errs.append(f"{w}: kind {r['kind']!r} fora da matriz MM")
            continue
        if r["status"] not in STATUSES:
            errs.append(f"{w}: status invalido")
        if type(r["contiguous"]) is not bool:
            errs.append(f"{w}: contiguous deve ser bool")
        # Desenho sem fonte DTS nesta lane: tamanho e fonte null.
        if r["size_bytes"] is not None:
            errs.append(f"{w}: size_bytes deve ser null (sem fonte)")
        if r["source"] is not None:
            errs.append(f"{w}: source deve ser null nesta lane")
        kind = r["kind"]
        if kind in ("cma", "dmaheap-cma") and r["contiguous"] is not True:
            errs.append(f"{w}: {kind} deve ser contiguous=true")
        if kind == "dmaheap-system" and r["contiguous"] is not False:
            errs.append(f"{w}: dmaheap-system nao promete contiguidade")
        if kind == "ion-legacy" and r["status"] != "legacy-migrate":
            errs.append(f"{w}: ion-legacy exige status legacy-migrate")
        if kind != "ion-legacy" and r["status"] == "legacy-migrate":
            errs.append(f"{w}: legacy-migrate e so do ion-legacy")
        if kind == "dmaheap-cma":
            if not is_name(r["backed_by"]):
                errs.append(f"{w}: dmaheap-cma exige backed_by (pool cma)")
        elif r["backed_by"] is not None:
            errs.append(f"{w}: so dmaheap-cma tem backed_by")
        regions[r["name"]] = r
    kinds = {r["kind"] for r in regions.values()}
    if regions and not REQUIRED_KINDS <= kinds:
        errs.append(f"matriz exige kinds {sorted(REQUIRED_KINDS)}")
    for name, r in regions.items():
        if r["kind"] == "dmaheap-cma" and is_name(r["backed_by"]):
            pool = regions.get(r["backed_by"])
            if pool is None or pool["kind"] != "cma":
                errs.append(f"{name}: backed_by nao e pool cma existente")

    rels = []
    seen = set()
    raw = doc.get("relations")
    if type(raw) is not list or not raw:
        errs.append("relations deve ser lista nao-vazia")
        raw = []
    for i, rel in enumerate(raw):
        w = f"relations[{i}]"
        if not exact(rel, RELATION, w, errs):
            continue
        if rel["kind"] not in REL_KINDS:
            errs.append(f"{w}: kind de relacao invalido")
            continue
        if type(rel["exclusive"]) is not bool:
            errs.append(f"{w}: exclusive deve ser bool")
            continue
        a, b = rel["from"], rel["to"]
        if a not in regions or b not in regions:
            errs.append(f"{w}: endpoint inexistente")
            continue
        if a == b:
            errs.append(f"{w}: auto-relacao proibida")
            continue
        key = (a, b, rel["kind"])
        rev = (b, a, rel["kind"])
        if key in seen or (rel["kind"] in ("must-not-overlap",
                                           "shares-pool-with")
                           and rev in seen):
            errs.append(f"{w}: relacao duplicada")
            continue
        seen.add(key)
        trip = (regions[a]["kind"], regions[b]["kind"], rel["kind"])
        if trip not in ALLOWED:
            errs.append(f"{w}: relacao {trip} fora da matriz")
            continue
        if rel["kind"] == "backs" and rel["exclusive"] is not True:
            errs.append(f"{w}: backs deve ser exclusive=true (sem dupla "
                        "contagem do pool)")
        if rel["kind"] != "backs" and rel["exclusive"] is not False:
            errs.append(f"{w}: exclusive=true e so de backs")
        rels.append(rel)

    # Coerencia campo x relacao + exclusividade 1:1 do pool.
    backs = [(r["from"], r["to"]) for r in rels if r["kind"] == "backs"]
    for name, r in regions.items():
        if r["kind"] == "dmaheap-cma":
            incoming = [a for a, b in backs if b == name]
            if incoming != [r["backed_by"]]:
                errs.append(f"{name}: backs de entrada {incoming} != "
                            f"backed_by {r['backed_by']!r}")
    pools = [a for a, _ in backs]
    if len(pools) != len(set(pools)):
        errs.append("pool cma backa mais de um dmaheap-cma (dupla contagem)")
    # Cobertura: migracao do ION e nao-sobreposicao cma x reserved.
    migrated = {r["from"] for r in rels if r["kind"] == "migrates-to"}
    for name, r in regions.items():
        if r["kind"] == "ion-legacy" and name not in migrated:
            errs.append(f"{name}: ion-legacy sem migrates-to p/ dmaheap")
    overlap = {frozenset((r["from"], r["to"])) for r in rels
               if r["kind"] == "must-not-overlap"}
    phys = [n for n, r in regions.items()
            if r["kind"] in ("cma", "reserved")]
    for i, a in enumerate(phys):
        for b in phys[i + 1:]:
            if frozenset((a, b)) not in overlap:
                errs.append(f"sem must-not-overlap entre {a} e {b}")
    # Anti-contrabando em qualquer string do documento.
    def walk(x):
        if type(x) is str:
            low = x.lower()
            for bad in FORBIDDEN_TEXT:
                # zram_scope e o unico lugar onde 'zram' pode aparecer.
                if bad in low and x != "out-of-scope-zram9":
                    errs.append(f"texto proibido: {bad!r} em {x!r}")
        elif type(x) is dict:
            for v in x.values():
                walk(v)
        elif type(x) is list:
            for v in x:
                walk(v)
    walk(doc)
    return errs


def main(argv):
    if len(argv) != 2:
        print("uso: mm14_checker.py <descritor.json>", file=sys.stderr)
        return 2
    try:
        with open(argv[1], encoding="utf-8") as fh:
            doc = json.load(fh)
    except (OSError, ValueError) as exc:
        print(f"FAIL leitura: {exc}")
        return 1
    errs = check(doc)
    if errs:
        for e in errs:
            print(f"FAIL {e}")
        return 1
    print("PASS mm14 desenho CMA/ION-dmaheap (NAO-FLASHABLE, HW=0)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
