#!/usr/bin/env python3
"""Checker fail-closed w7-73-spi7 (stdlib). Uso: spi7_check.py <matriz.json>
Exit 0 = PASS, 1 = FAIL. Chaves exatas, tipo estrito (bool != int),
valores canonicos exatos, sem duplicata, sem 'okay', sem caminho-home,
sem IP. Header zero nao conclui nada: conclusao!=null, causa eliminada/
confirmada, probabilidade ou parametro preenchido = FAIL."""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from spi7_modelo import matriz_canonica  # noqa: E402

IP_RE = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")


def _strict_eq(a, b):
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return set(a) == set(b) and all(_strict_eq(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(
            _strict_eq(x, y) for x, y in zip(a, b))
    return a == b


def _scan(obj, errs):
    if isinstance(obj, str):
        if obj == "okay" or "okay" in obj.split():
            errs.append("status okay proibido")
        if ("/ho" + "me/") in obj:
            errs.append("caminho-home proibido")
        if IP_RE.search(obj):
            errs.append("IP proibido")
    elif isinstance(obj, dict):
        for k, v in obj.items():
            _scan(k, errs)
            _scan(v, errs)
    elif isinstance(obj, list):
        for v in obj:
            _scan(v, errs)


def check(data):
    errs = []
    if not isinstance(data, dict):
        return ["raiz nao e objeto"]
    _scan(data, errs)
    canon = matriz_canonica()
    if set(data) != set(canon):
        errs.append(f"chaves raiz divergem: {sorted(set(data) ^ set(canon))}")
        return errs
    # Comparacao estrita integral contra o canonico: qualquer desvio
    # (flip, dono chutado, causa eliminada/confirmada, probabilidade,
    # parametro preenchido, gate executado/autorizante, acao permitida,
    # conclusao, hw/flashable/authorizes) e FAIL.
    for key in canon:
        if not _strict_eq(data[key], canon[key]):
            errs.append(f"campo {key} diverge do canonico quarentena")
    # Duplicatas explicitas (listas de ids/blockers).
    for field in ("inferencias_proibidas", "blockers"):
        v = data.get(field)
        if isinstance(v, list) and len(v) != len(set(map(str, v))):
            errs.append(f"duplicata em {field}")
    return errs


def main(argv):
    if len(argv) != 2:
        print("FAIL uso: spi7_check.py <matriz.json>")
        return 1
    try:
        data = json.loads(Path(argv[1]).read_text(encoding="utf-8"))
    except Exception as exc:  # JSON ilegivel/ausente = FAIL
        print(f"FAIL leitura: {exc.__class__.__name__}")
        return 1
    errs = check(data)
    if errs:
        for e in errs:
            print(f"FAIL {e}")
        return 1
    print("PASS w7-73-spi7 header-zero quarentena (HW=0, authorizes=false)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
