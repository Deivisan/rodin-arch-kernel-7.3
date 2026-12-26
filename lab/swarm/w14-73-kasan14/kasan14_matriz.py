"""Matriz de desenho KASAN/debug (lane w14-73-kasan14).

NAO-FLASHABLE, HW=0, authorizes=false. Desenho offline, sem medida:
presenca de qualquer feature = null (nem presente, nem ausente),
nenhum relatorio alegado (report_count=null, nem 0), custo de RAM
null (shadow/overhead nao calculados nem estimados nesta lane).
dt_total_gib=12 e total declarado (DT/contexto), nao medicao e nao
autoriza derivar custo de shadow a partir dele.
"""
import copy

# Feature -> simbolo CONFIG esperado (desenho; presenca segue null).
FEATURES = {
    "kasan-generic": "CONFIG_KASAN_GENERIC",
    "kasan-sw-tags": "CONFIG_KASAN_SW_TAGS",
    "kasan-hw-tags": "CONFIG_KASAN_HW_TAGS",
    "kfence": "CONFIG_KFENCE",
    "kcsan": "CONFIG_KCSAN",
    "ubsan": "CONFIG_UBSAN",
    "debug-info": "CONFIG_DEBUG_INFO",
    "lockdep": "CONFIG_PROVE_LOCKING",
}

KASAN_MODES = ("kasan-generic", "kasan-sw-tags", "kasan-hw-tags")

# Pares que o desenho trata como nao co-habilitaveis (a verificar na
# fonte upstream antes de qualquer config real): modos KASAN entre si
# e KCSAN contra qualquer modo KASAN. Ausencia de par aqui NAO alega
# compatibilidade (ex.: kfence/ubsan/lockdep x kasan = desconhecido).
REQUIRED_PAIRS = frozenset({
    frozenset(("kasan-generic", "kasan-sw-tags")),
    frozenset(("kasan-generic", "kasan-hw-tags")),
    frozenset(("kasan-sw-tags", "kasan-hw-tags")),
    frozenset(("kcsan", "kasan-generic")),
    frozenset(("kcsan", "kasan-sw-tags")),
    frozenset(("kcsan", "kasan-hw-tags")),
})

PAPEIS = {
    "kasan-generic": "modo shadow generico; presenca/custo desconhecidos",
    "kasan-sw-tags": "modo tags software; presenca/custo desconhecidos",
    "kasan-hw-tags": "modo tags hardware (MTE); suporte MT6899 nao alegado",
    "kfence": "amostragem heap; compatibilidade com KASAN nao alegada",
    "kcsan": "data-race; nao co-habilitar com modo KASAN neste desenho",
    "ubsan": "UB sanitizer; compatibilidade nao alegada",
    "debug-info": "simbolos p/ relatorio futuro; nenhum relatorio alegado",
    "lockdep": "validador locking; presenca desconhecida",
}


def _feature(name):
    return {"name": name, "config": FEATURES[name], "presence": None,
            "status": "unknown", "ram_cost_bytes": None,
            "report_claimed": False}


MATRIZ = {
    "lane": "w14-73-kasan14",
    "kernel": "7.3",
    "soc": "MT6899",
    "device": "rodin",
    "flashable": False,
    "authorizes": False,
    "hw_evidence": 0,
    "verdict": "NO_GO_KASAN14",
    "report": {"claim_report": False, "report_count": None,
               "last_report": None, "source": None},
    "ram_cost": {"dt_total_gib": 12, "shadow_bytes": None,
                 "overhead_bytes": None, "overhead_percent": None,
                 "claim_ram_cost": False, "source": None},
    "features": [_feature(n) for n in FEATURES],
    "relations": [
        {"from": a, "to": b, "kind": "must-not-coenable"}
        for a, b in sorted(tuple(sorted(p)) for p in REQUIRED_PAIRS)
    ],
}


def build_doc():
    """Descritor canonico (copia profunda; mutar nao vaza p/ a matriz)."""
    return copy.deepcopy(MATRIZ)


def classify_pair(a, b):
    """'must-not-coenable' se par exigido, senao 'unknown-not-claimed'."""
    if frozenset((a, b)) in REQUIRED_PAIRS:
        return "must-not-coenable"
    return "unknown-not-claimed"
