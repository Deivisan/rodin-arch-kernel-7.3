"""Quota17 (kernel 7.3 rodin, NAO-FLASHABLE): desenho fail-closed.

Eixo: presenca null, sem limite alegado. Enquanto nao houver evidencia
de hardware (HW=0), qualquer afirmacao de presenca, limite, unidade,
fonte ou reivindicacao de quota e rejeitada. Somente o registro
canonico abaixo passa; todo desvio falha fechado (fail-closed).
Nada aqui autoriza flash, push ou escrita em UFS.
"""
import copy
import json

LANE = "w17-73-quota17"
KERNEL = "7.3"
DESIGN = "presence-null-no-limit-claimed"

CANONICAL = {
    "lane": LANE,
    "kernel": KERNEL,
    "design": DESIGN,
    "flashable": False,
    "hw": 0,
    "authorizes": False,
    "quota": {
        "presence": None,
        "limit": None,
        "claimed": False,
        "unit": None,
        "source": None,
    },
}

TOP_KEYS = frozenset(CANONICAL)
QUOTA_KEYS = frozenset(CANONICAL["quota"])


def canonical():
    return copy.deepcopy(CANONICAL)


def _is_bool(v):
    return type(v) is bool


def validate(record):
    """Retorna lista de codigos de erro; vazia == PASS. Fail-closed."""
    errs = []
    if type(record) is not dict:
        return ["record-not-object"]
    keys = set(record)
    if keys - TOP_KEYS:
        errs.append("unknown-top-key")
    if TOP_KEYS - keys:
        errs.append("missing-top-key")
    if record.get("lane") != LANE:
        errs.append("lane-mismatch")
    if record.get("kernel") != KERNEL:
        errs.append("kernel-mismatch")
    if record.get("design") != DESIGN:
        errs.append("design-mismatch")
    # flashable: bool exato False (0/"false"/None nao servem)
    if not _is_bool(record.get("flashable")) or record.get("flashable") is not False:
        errs.append("flashable-not-false")
    # hw: int exato 0 (bool e subclasse de int: rejeitar)
    hw = record.get("hw")
    if type(hw) is not int or hw != 0:
        errs.append("hw-not-zero")
    if not _is_bool(record.get("authorizes")) or record.get("authorizes") is not False:
        errs.append("authorizes-not-false")

    quota = record.get("quota")
    if type(quota) is not dict:
        errs.append("quota-not-object")
        return errs
    qkeys = set(quota)
    if qkeys - QUOTA_KEYS:
        errs.append("unknown-quota-key")
    if QUOTA_KEYS - qkeys:
        errs.append("missing-quota-key")
    # Nucleo do eixo: presenca null, nenhum limite alegado.
    if quota.get("presence") is not None:
        errs.append("presence-not-null")
    if quota.get("limit") is not None:
        errs.append("limit-alleged")
    if not _is_bool(quota.get("claimed")) or quota.get("claimed") is not False:
        errs.append("claimed-not-false")
    if quota.get("unit") is not None:
        errs.append("unit-alleged")
    if quota.get("source") is not None:
        errs.append("source-alleged")
    return errs


def _no_dupes(pairs):
    obj = {}
    for k, v in pairs:
        if k in obj:
            raise ValueError("duplicate-key:%s" % k)
        obj[k] = v
    return obj


def _reject_const(name):
    raise ValueError("non-json-constant:%s" % name)


def loads_strict(text):
    """JSON estrito: sem chaves duplicadas, sem NaN/Infinity."""
    return json.loads(text, object_pairs_hook=_no_dupes,
                      parse_constant=_reject_const)


def validate_text(text):
    try:
        record = loads_strict(text)
    except (ValueError, TypeError) as exc:
        return ["invalid-json:%s" % exc]
    return validate(record)
