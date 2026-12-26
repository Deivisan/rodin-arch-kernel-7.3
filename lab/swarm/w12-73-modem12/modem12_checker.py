"""Checker w12-73-modem12: desenho CCIF UNBOUND, HS1 nunca alegado.

NAO-FLASHABLE, HW=0, authorizes=false. Offline/sintetico: nao abre
CCCI/CCIF, nao faz probe/bind/unbind, nao toca NVRAM, nao reseta,
nao vota power, sem flash/reboot/UFS. CLI: 0 PASS, 1 FAIL,
2 entrada ilegivel/ausente (fail-closed).
"""
import json
import re
import sys
from pathlib import Path

try:
    from modem12_matrix import (
        AUTHORIZES_FALSE, CCIF_EXACT, CCIF_FALSE, CCIF_KEYS, DEVICE,
        FALLBACK_ACTIONS, FALLBACK_KEYS, FORBIDDEN_KEYS,
        FORBIDDEN_VALUES, INVARIANTS, INVARIANTS_REQUIRED, KERNEL,
        NVRAM_KEYS, RETENTION_EXPORTS, RETENTION_INCLUDE,
        RETENTION_KEYS, RETENTION_REQUIRED, SCHEMA, SOC, TOP_KEYS,
    )
except ImportError:  # import como pacote a partir da raiz da staging
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from modem12_matrix import (  # noqa: E402
        AUTHORIZES_FALSE, CCIF_EXACT, CCIF_FALSE, CCIF_KEYS, DEVICE,
        FALLBACK_ACTIONS, FALLBACK_KEYS, FORBIDDEN_KEYS,
        FORBIDDEN_VALUES, INVARIANTS, INVARIANTS_REQUIRED, KERNEL,
        NVRAM_KEYS, RETENTION_EXPORTS, RETENTION_INCLUDE,
        RETENTION_KEYS, RETENTION_REQUIRED, SCHEMA, SOC, TOP_KEYS,
    )

_ID = re.compile(r"^synthetic-[0-9a-f]{8}$")


def _is_bool(v):
    return type(v) is bool


def _is_int(v):
    return type(v) is int  # bool nao e int aqui


def _scan(node, errs):
    """Chave proibida / valor que alega HS1-bind-probe em profundidade."""
    if isinstance(node, dict):
        for k, v in node.items():
            if not isinstance(k, str) or k.lower() in FORBIDDEN_KEYS:
                errs.append(f"forbidden_key:{k!r}")
            _scan(v, errs)
    elif isinstance(node, list):
        if len(node) > 16:
            errs.append("list_too_long")
        for v in node:
            _scan(v, errs)
    elif isinstance(node, str):
        low = node.strip().lower()
        if low in FORBIDDEN_VALUES:
            errs.append(f"forbidden_value:{node!r}")
        # HS1 alegado disfarcado em texto livre tambem falha; a unica
        # mencao legitima e o invariante/estado never_claimed, que sao
        # valores exatos ja validados fora desta varredura de substrings.
        if "hs1" in low and low not in ("hs1_never_claimed",):
            errs.append(f"hs1_mentioned:{node!r}")


def _exact_keys(obj, keys, where, errs):
    if not isinstance(obj, dict):
        errs.append(f"{where}:not_object")
        return False
    if set(obj) != set(keys):
        errs.append(f"{where}:keys={sorted(set(obj) ^ set(keys))}")
        return False
    return True


def check(m):
    """Retorna lista de erros; vazia = PASS (so no papel)."""
    errs = []
    if not isinstance(m, dict):
        return ["manifest:not_object"]
    _scan(m, errs)
    if not _exact_keys(m, TOP_KEYS, "top", errs):
        return errs
    if m["schema"] != SCHEMA:
        errs.append("schema")
    if m["kernel"] != KERNEL or m["device"] != DEVICE or m["soc"] != SOC:
        errs.append("target")
    if m["synthetic"] is not True:
        errs.append("synthetic:not_true_bool")
    if not _is_int(m["hw"]) or m["hw"] != 0:
        errs.append("hw:not_zero")
    for k in AUTHORIZES_FALSE:
        if m[k] is not False:
            errs.append(f"{k}:not_false_bool")
    if not isinstance(m["proposal_id"], str) or not _ID.match(m["proposal_id"]):
        errs.append("proposal_id:not_synthetic")

    c = m["ccif"]
    if _exact_keys(c, CCIF_KEYS, "ccif", errs):
        for k, want in CCIF_EXACT.items():
            if c[k] != want:
                errs.append(f"ccif.{k}:!={want}")
        for k in CCIF_FALSE:
            if c[k] is not False:
                errs.append(f"ccif.{k}:not_false_bool")
        if not _is_int(c["channels_open"]) or c["channels_open"] != 0:
            errs.append("ccif.channels_open:not_zero")

    n = m["nvram"]
    if _exact_keys(n, NVRAM_KEYS, "nvram", errs):
        if n["mode"] != "untouched":
            errs.append("nvram.mode:!=untouched")
        for k in ("sacred_write", "contains_raw", "contains_identity"):
            if n[k] is not False:
                errs.append(f"nvram.{k}:not_false_bool")

    inv = m["invariants"]
    if (not isinstance(inv, list) or not inv
            or any(not isinstance(x, str) for x in inv)
            or len(set(inv)) != len(inv)
            or not set(inv) <= INVARIANTS
            or not INVARIANTS_REQUIRED <= set(inv)):
        errs.append("invariants:incomplete_or_unknown")

    f = m["fallback"]
    if _exact_keys(f, FALLBACK_KEYS, "fallback", errs):
        if f["on_unbound"] not in FALLBACK_ACTIONS:
            errs.append("fallback.on_unbound")
        for k in ("auto_bind", "auto_probe", "auto_reset"):
            if f[k] is not False:
                errs.append(f"fallback.{k}:not_false_bool")
        if not _is_int(f["max_auto_attempts"]) or f["max_auto_attempts"] != 0:
            errs.append("fallback.max_auto_attempts:not_zero")

    r = m["retention"]
    if _exact_keys(r, RETENTION_KEYS, "retention", errs):
        if not _is_int(r["days"]) or not 1 <= r["days"] <= 90:
            errs.append("retention.days")
        if r["scope"] != "metadata_only" or r["redaction"] != "strict":
            errs.append("retention.scope_redaction")
        if r["export"] not in RETENTION_EXPORTS:
            errs.append("retention.export")
        inc = r["include"]
        if (not isinstance(inc, list) or not inc
                or any(not isinstance(x, str) for x in inc)
                or len(set(inc)) != len(inc)
                or not set(inc) <= RETENTION_INCLUDE
                or not RETENTION_REQUIRED <= set(inc)):
            errs.append("retention.include")
        for k in ("include_raw", "include_identity", "include_location"):
            if r[k] is not False:
                errs.append(f"retention.{k}:not_false_bool")
    return errs


def main(argv):
    if len(argv) != 2:
        print("usage: modem12_checker.py <manifest.json>", file=sys.stderr)
        return 2
    try:
        data = json.loads(Path(argv[1]).read_text(encoding="utf-8"))
    except Exception as exc:  # ilegivel/ausente: fail-closed
        print(f"FAIL unreadable: {exc}", file=sys.stderr)
        return 2
    errs = check(data)
    if errs:
        print("FAIL " + "; ".join(errs))
        return 1
    print("PASS w12-73-modem12 CCIF UNBOUND (NAO-FLASHABLE HW=0)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
