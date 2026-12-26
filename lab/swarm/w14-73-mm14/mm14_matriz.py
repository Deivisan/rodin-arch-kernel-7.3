"""Matriz de desenho MM (lane w14-73-mm14): CMA / ION legado / dma-heaps.

NAO-FLASHABLE, HW=0, authorizes=false. Desenho offline, sem medida:
page_size=null, memoria livre/medida=null, tamanhos de pool=null.
dt_total_gib=12 e total declarado (DT/contexto), nao medicao.
zram/swap fora de escopo (lane zram9) -- nao duplicar.
"""
import copy

# Espelho declarativo da matriz do checker; teste confere igualdade.
ALLOWED = {
    ("cma", "dmaheap-cma", "backs"),
    ("ion-legacy", "dmaheap-cma", "migrates-to"),
    ("ion-legacy", "dmaheap-system", "migrates-to"),
    ("cma", "reserved", "must-not-overlap"),
    ("reserved", "cma", "must-not-overlap"),
    ("cma", "cma", "must-not-overlap"),
    ("reserved", "reserved", "must-not-overlap"),
}

# Leitura do desenho: papel de cada kind e o que ele NAO pode prometer.
PAPEIS = {
    "cma": "pool fisico contiguo; backa 1 dmaheap-cma, exclusivo",
    "reserved": "regiao reservada; nunca sobrepoe pool cma",
    "ion-legacy": "legado; so migra p/ dmaheap, nunca backa pool",
    "dmaheap-system": "heap system; sem contiguidade, sem pool fixo",
    "dmaheap-cma": "heap cma; contiguo via backed_by de 1 pool cma",
}

MATRIZ = {
    "lane": "w14-73-mm14",
    "kernel": "7.3",
    "soc": "MT6899",
    "device": "rodin",
    "flashable": False,
    "authorizes": False,
    "hw_evidence": 0,
    "verdict": "NO_GO_MM14",
    "page_size_bytes": None,
    "page_size_source": None,
    "memory": {
        "dt_total_gib": 12,
        "free_bytes": None,
        "measured_bytes": None,
        "available_bytes": None,
        "claim_free": False,
        "claim_measured": False,
    },
    "zram_scope": "out-of-scope-zram9",
    "regions": [
        {"name": "pool_cma_camera", "kind": "cma", "size_bytes": None,
         "source": None, "contiguous": True, "backed_by": None,
         "status": "designed"},
        {"name": "reserved_firmware", "kind": "reserved",
         "size_bytes": None, "source": None, "contiguous": True,
         "backed_by": None, "status": "unknown"},
        {"name": "ion_legado", "kind": "ion-legacy", "size_bytes": None,
         "source": None, "contiguous": False, "backed_by": None,
         "status": "legacy-migrate"},
        {"name": "heap_system", "kind": "dmaheap-system",
         "size_bytes": None, "source": None, "contiguous": False,
         "backed_by": None, "status": "designed"},
        {"name": "heap_cma", "kind": "dmaheap-cma", "size_bytes": None,
         "source": None, "contiguous": True,
         "backed_by": "pool_cma_camera", "status": "designed"},
    ],
    "relations": [
        {"from": "pool_cma_camera", "to": "heap_cma", "kind": "backs",
         "exclusive": True},
        {"from": "ion_legado", "to": "heap_cma", "kind": "migrates-to",
         "exclusive": False},
        {"from": "pool_cma_camera", "to": "reserved_firmware",
         "kind": "must-not-overlap", "exclusive": False},
    ],
}


def build_doc():
    """Descritor canonico (copia profunda; mutar nao vaza p/ a matriz)."""
    return copy.deepcopy(MATRIZ)


def classify(from_kind, to_kind, relation_kind):
    """'allowed' se o triple esta na matriz, senao 'denied' (fail-closed)."""
    if (from_kind, to_kind, relation_kind) in ALLOWED:
        return "allowed"
    return "denied"
