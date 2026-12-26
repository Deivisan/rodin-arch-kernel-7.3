#!/usr/bin/env python3
"""Checker fail-closed CONSYS/WMT/STP (w1-73-connsys).

Valida um manifesto JSON de proposta de inspecao do subsistema de
conectividade (Wi-Fi/BT/GPS/FM) no rodin (MT6899, Linux 7.3).
NAO-FLASHABLE: nao abre dispositivo, nao liga o CONSYS, nao carrega
firmware, nao le particao, nao executa nada do manifesto — so julga
a proposta. Qualquer duvida, campo desconhecido, tipo errado ou
operacao fora da allowlist = FAIL.
Uso: checker.py MANIFESTO.json (exit 0=PASS, 1=FAIL, 2=ilegivel).
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from matrix import (  # noqa: E402
    ALLOWED_DRIVERS, ALLOWED_MODES, ALLOWED_OPS, ALLOWED_PARTITIONS,
    CONNSYS_NODES, DRIVER_STATES, FIRMWARE_EXTENSIONS, FIRMWARE_PREFIXES,
    FORBIDDEN_KEYS, FORBIDDEN_OPS, OP_KEYS, SACRED_PARTITIONS, SCHEMA,
    TOP_KEYS,
)

SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
FIRMWARE_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
SHELL_META = set(";&|$`\\'\"<>\n\r\t *?[]{}()!#~")
BY_NAME = "/dev/block/by-name/"


def _scan_forbidden(obj, path, errs):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if not isinstance(k, str):
                errs.append(f"{path}: chave nao-string {k!r}")
                continue
            if k.lower() in FORBIDDEN_KEYS:
                errs.append(f"{path}.{k}: chave proibida (conteudo/identidade)")
            _scan_forbidden(v, f"{path}.{k}", errs)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            _scan_forbidden(v, f"{path}[{i}]", errs)


def _is_firmware(name):
    return (FIRMWARE_RE.match(name) is not None
            and any(name.endswith(ext) for ext in FIRMWARE_EXTENSIONS)
            and any(name.startswith(p) for p in FIRMWARE_PREFIXES))


def _check_target(target, op, where, errs):
    """Retorna nome da particao sagrada tocada, ou None."""
    if not isinstance(target, str) or not target:
        errs.append(f"{where}.target: ausente ou nao-string")
        return None
    if any(c in SHELL_META for c in target) or ".." in target:
        errs.append(f"{where}.target: metacaractere/traversal proibido: {target!r}")
        return None
    if target in CONNSYS_NODES:
        if op not in ("stat", "read_metadata", "list_devices"):
            errs.append(f"{where}: op {op!r} proibida em no CONSYS {target}")
        return None
    if target.startswith(BY_NAME):
        name = target[len(BY_NAME):]
        if "/" in name or name not in ALLOWED_PARTITIONS:
            errs.append(f"{where}.target: fora da allowlist: {target!r}")
            return None
        return name if name in SACRED_PARTITIONS else None
    if "/" not in target and _is_firmware(target):
        if op not in ("stat", "read_metadata", "hash_readonly"):
            errs.append(f"{where}: op {op!r} proibida em firmware {target}")
        return None
    errs.append(f"{where}.target: fora da allowlist: {target!r}")
    return None


def _check_op(raw, idx, errs):
    where = f"operations[{idx}]"
    if not isinstance(raw, dict):
        errs.append(f"{where}: nao e objeto")
        return
    extra = set(raw) - OP_KEYS
    if extra:
        errs.append(f"{where}: chaves desconhecidas {sorted(extra)}")
    op = raw.get("op")
    if op in FORBIDDEN_OPS:
        errs.append(f"{where}.op: operacao proibida {op!r}")
        return
    if op not in ALLOWED_OPS:
        errs.append(f"{where}.op: fora da allowlist {op!r}")
        return
    if raw.get("mode") not in ALLOWED_MODES:
        errs.append(f"{where}.mode: deve ser ro/readonly, veio {raw.get('mode')!r}")

    if op == "probe_driver":
        if raw.get("driver") not in ALLOWED_DRIVERS:
            errs.append(f"{where}.driver: fora da allowlist {raw.get('driver')!r}")
        if raw.get("state") not in DRIVER_STATES:
            errs.append(
                f"{where}.state: {raw.get('state')!r} nao prova presenca/ausencia"
                " (fail-closed)")
        if "target" in raw:
            _check_target(raw["target"], op, where, errs)
        return

    if op == "list_devices":
        if "target" in raw:
            _check_target(raw["target"], op, where, errs)
        return

    sacred = _check_target(raw.get("target"), op, where, errs)

    if op == "hash_readonly":
        if raw.get("hash_algo") != "sha256":
            errs.append(f"{where}.hash_algo: deve ser sha256")
        hashes = raw.get("hashes")
        if (not isinstance(hashes, list) or len(hashes) < 2
                or not all(isinstance(h, str) and SHA256_RE.match(h) for h in hashes)):
            errs.append(f"{where}.hashes: exige >=2 sha256 hex validos (leitura dupla)")
        elif len(set(hashes)) != 1:
            errs.append(f"{where}.hashes: leituras divergentes (alvo instavel?)")
        rc = raw.get("read_count")
        if not isinstance(rc, int) or isinstance(rc, bool) or rc < 2:
            errs.append(f"{where}.read_count: exige inteiro >=2")
        elif isinstance(hashes, list) and rc != len(hashes):
            errs.append(f"{where}.read_count != len(hashes)")
    elif sacred and op not in ("stat", "read_metadata"):
        errs.append(f"{where}: {op!r} proibida em particao sagrada {sacred}")


def check(manifest):
    """Retorna lista de erros; vazia = PASS. Fail-closed em tudo."""
    errs = []
    if not isinstance(manifest, dict):
        return ["manifesto: nao e objeto JSON"]
    _scan_forbidden(manifest, "$", errs)
    extra = set(manifest) - TOP_KEYS
    if extra:
        errs.append(f"chaves desconhecidas no topo: {sorted(extra)}")
    missing = TOP_KEYS - set(manifest)
    if missing:
        errs.append(f"chaves obrigatorias ausentes: {sorted(missing)}")
    if manifest.get("schema") != SCHEMA:
        errs.append(f"schema: deve ser {SCHEMA!r}")
    if manifest.get("kernel") != "7.3":
        errs.append("kernel: esta lane e so 7.3")
    if manifest.get("device") != "rodin":
        errs.append("device: deve ser rodin")
    if manifest.get("soc") != "mt6899":
        errs.append("soc: deve ser mt6899")
    for flag in ("flashable", "authorizes_flash", "authorizes_write"):
        # bool exato: 0/""/None nao contam como False declarado.
        if manifest.get(flag) is not False:
            errs.append(f"{flag}: deve ser false explicito (NAO-FLASHABLE)")
    if not isinstance(manifest.get("synthetic"), bool):
        errs.append("synthetic: deve ser bool explicito")
    ops = manifest.get("operations")
    if not isinstance(ops, list) or not ops:
        errs.append("operations: lista nao-vazia obrigatoria")
    else:
        for i, raw in enumerate(ops):
            _check_op(raw, i, errs)
    return errs


def main(argv):
    if len(argv) != 2:
        print("FAIL uso: checker.py MANIFESTO.json")
        return 2
    try:
        manifest = json.loads(Path(argv[1]).read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        print(f"FAIL entrada ilegivel (fail-closed): {exc}")
        return 2
    errs = check(manifest)
    if errs:
        for e in errs:
            print(f"FAIL {e}")
        return 1
    print("PASS manifesto CONSYS/WMT/STP somente-leitura (NAO-FLASHABLE)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
