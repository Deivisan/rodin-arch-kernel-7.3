"""Checker w12-73-gps12: desenho GNSS, privacidade total (fail-closed).

NAO-FLASHABLE, HW=0, authorizes_*=false. Offline: nao abre dispositivo,
nao coleta/localiza/compartilha/retem nada, nao liga RF, nao conecta
rede, nao faz flash/reboot/escrita. So julga se um DESENHO declarado
e fechado em todas as categorias de privacidade. Passar nao autoriza
implementar, coletar ou executar coisa alguma no aparelho.

CLI: gps12_checker.py <manifesto.json | ->  (0 PASS, 1 FAIL, 2 ilegivel)
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gps12_matrix import (  # noqa: E402
    DESIGN_OPS, DEVICE, FALSE_FLAGS, FORBIDDEN_KEYS, FORBIDDEN_OPS,
    FORBIDDEN_VALUE_MARKERS, KERNEL, MAX_MANIFEST_BYTES, MAX_OPERATIONS,
    MODE, OPERATION_KEYS, REQUIRED_OPS, SCHEMA, SOC, TOP_LEVEL_KEYS,
)

_COORD_PAIR = re.compile(r"-?\d{1,3}\.\d{3,}\s*[,;]\s*-?\d{1,3}\.\d{3,}")
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
_IPV4 = re.compile(r"\b\d{1,3}(?:\.\d{1,3}){3}\b")
_MAC = re.compile(r"\b(?:[0-9a-f]{2}[:-]){5}[0-9a-f]{2}\b", re.I)
_LONG_DIGITS = re.compile(r"\d{10,}")
_TRAVERSAL = re.compile(r"\.\.|[*?~$`;&|<>\\]|\s")


def _norm_key(key: object) -> str:
    return re.sub(r"[\s\-]+", "_", str(key).strip().lower())


def _scan(node: object, errors: list[str], where: str = "$") -> None:
    """Chave proibida / valor vazante em qualquer profundidade."""
    if isinstance(node, dict):
        for key, val in node.items():
            if not isinstance(key, str):
                errors.append(f"{where}: chave nao-string")
                continue
            if _norm_key(key) in FORBIDDEN_KEYS:
                errors.append(f"{where}: chave proibida {key!r}")
            _scan(val, errors, f"{where}.{key}")
    elif isinstance(node, list):
        for i, val in enumerate(node):
            _scan(val, errors, f"{where}[{i}]")
    elif isinstance(node, str):
        low = node.lower()
        for marker in FORBIDDEN_VALUE_MARKERS:
            if marker in low:
                errors.append(f"{where}: marcador proibido {marker!r}")
        for name, rx in (("coordenadas", _COORD_PAIR), ("email", _EMAIL),
                         ("ipv4", _IPV4), ("mac", _MAC),
                         ("digitos-longos", _LONG_DIGITS)):
            if rx.search(node):
                errors.append(f"{where}: valor proibido ({name})")
    elif node is None or isinstance(node, (bool, int, float)):
        return
    else:
        errors.append(f"{where}: tipo nao suportado {type(node).__name__}")


def validate_manifest(manifest: object) -> list[str]:
    """Retorna lista de erros; vazia = PASS. Fail-closed em tudo."""
    errors: list[str] = []
    if not isinstance(manifest, dict):
        return ["manifesto nao e objeto"]
    _scan(manifest, errors)

    keys = set(manifest)
    if keys != TOP_LEVEL_KEYS:
        errors.append(
            f"chaves topo divergem: faltam={sorted(TOP_LEVEL_KEYS - keys)} "
            f"extras={sorted(keys - TOP_LEVEL_KEYS)}")
    for field, want in (("schema", SCHEMA), ("kernel", KERNEL),
                        ("device", DEVICE), ("soc", SOC)):
        if manifest.get(field) != want or not isinstance(manifest.get(field), str):
            errors.append(f"{field} != {want!r}")
    # HW=0: int exato zero; False/0.0/"0" nao contam como evidencia zero.
    hw = manifest.get("hw_evidence")
    if type(hw) is not int or hw != 0:
        errors.append("hw_evidence deve ser int 0 (HW=0, sem prova HW)")
    for flag in FALSE_FLAGS:
        if manifest.get(flag) is not False:
            errors.append(f"{flag} deve ser bool false exato")

    ops = manifest.get("operations")
    if not isinstance(ops, list) or not ops:
        errors.append("operations deve ser lista nao vazia")
        return errors
    if len(ops) > MAX_OPERATIONS:
        errors.append(f"operations > {MAX_OPERATIONS}")

    seen: set[tuple[str, str]] = set()
    covered: set[str] = set()
    for i, entry in enumerate(ops):
        where = f"operations[{i}]"
        if not isinstance(entry, dict):
            errors.append(f"{where}: nao e objeto")
            continue
        if set(entry) != OPERATION_KEYS:
            errors.append(f"{where}: campos devem ser {sorted(OPERATION_KEYS)}")
            continue
        op, target, state, mode = (entry["op"], entry["target"],
                                   entry["state"], entry["mode"])
        if not all(isinstance(v, str) for v in (op, target, state, mode)):
            errors.append(f"{where}: op/target/state/mode devem ser string")
            continue
        for v in (op, target, state, mode):
            if _TRAVERSAL.search(v) or v != v.lower() or not v:
                errors.append(f"{where}: token invalido {v!r}")
        if mode != MODE:
            errors.append(f"{where}: mode deve ser {MODE!r}")
        if op in FORBIDDEN_OPS or op not in DESIGN_OPS:
            errors.append(f"{where}: op proibida/desconhecida {op!r}")
            continue
        covered.add(op)
        targets = DESIGN_OPS[op]
        if target not in targets:
            errors.append(f"{where}: target fora da allowlist {target!r}")
            continue
        if state not in targets[target]:
            errors.append(
                f"{where}: estado nao-fechado {state!r} p/ {op}/{target}")
        pair = (op, target)
        if pair in seen:
            errors.append(f"{where}: operacao duplicada {pair}")
        seen.add(pair)

    missing = REQUIRED_OPS - covered
    if missing:
        errors.append(f"desenho incompleto, categorias ausentes: {sorted(missing)}")
    return errors


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print("uso: gps12_checker.py <manifesto.json | ->", file=sys.stderr)
        return 2
    try:
        raw = sys.stdin.buffer.read() if argv[1] == "-" else Path(argv[1]).read_bytes()
    except OSError as exc:
        print(f"FAIL ilegivel: {exc}", file=sys.stderr)
        return 2
    if len(raw) > MAX_MANIFEST_BYTES:
        print("FAIL manifesto > 64 KiB")
        return 1
    try:
        manifest = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        print(f"FAIL ilegivel: {exc}", file=sys.stderr)
        return 2
    errors = validate_manifest(manifest)
    if errors:
        for err in errors:
            print(f"FAIL {err}")
        return 1
    print("PASS desenho privacidade total fechado (NAO-FLASHABLE, HW=0)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
