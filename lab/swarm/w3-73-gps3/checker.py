#!/usr/bin/env python3
"""Checker fail-closed GNSS w3 (w3-73-gps3). NAO-FLASHABLE.

Julga manifesto JSON de proposta de inspecao somente-leitura do GNSS
no rodin (MT6899, Linux 7.3). Nao abre dispositivo, nao le particao,
nao liga RF/LNA/TCXO, nao conecta AGPS/SUPL, nao coleta localizacao
e nao executa nada do manifesto. Duvida = FAIL.
Uso: checker.py MANIFESTO.json (0=PASS, 1=FAIL, 2=ilegivel/ausente).
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from matrix import (  # noqa: E402
    ALLOWED_DRIVERS, ALLOWED_DT_PROPERTIES, ALLOWED_MODES, ALLOWED_OPS,
    ALLOWED_PARTITIONS, DRIVER_STATES, DT_NODES, DT_VALUE_CLASSES,
    FIRMWARE_SOURCES, FORBIDDEN_KEYS, FORBIDDEN_OPS,
    FORBIDDEN_VALUE_MARKERS, GNSS_NODES, HAL_INTERFACES,
    MAX_MANIFEST_BYTES, MAX_OPERATIONS, OP_KEYS, POWER_DOMAINS,
    POWER_STATES, SACRED_PARTITIONS, SCHEMA, SYSFS_NODES, TOP_KEYS,
)

SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
SHELL_META = set(";&|$`\\'\"<>\n\r\t *?[]{}()!#~")
BY_NAME = "/dev/block/by-name/"
FLAGS = ("flashable", "authorizes_flash", "authorizes_write",
         "authorizes_rf", "authorizes_location", "authorizes_network")


def _norm_key(k):
    return k.lower().replace("-", "_")


def _scan(obj, path, errs):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if not isinstance(k, str):
                errs.append(f"{path}: chave nao-string {k!r}")
                continue
            if _norm_key(k) in FORBIDDEN_KEYS:
                errs.append(f"{path}.{k}: chave proibida "
                            "(localizacao/conteudo/identidade/rede)")
            _scan(v, f"{path}.{k}", errs)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            _scan(v, f"{path}[{i}]", errs)
    elif isinstance(obj, str):
        low = obj.lower()
        if any(m in low for m in FORBIDDEN_VALUE_MARKERS):
            errs.append(f"{path}: valor proibido (NMEA/rede/flash): {obj!r}")
        if any(ord(c) < 0x20 for c in obj):
            errs.append(f"{path}: caractere de controle proibido")


def _check_target(target, op, where, errs):
    """Retorna particao sagrada tocada ou None."""
    if not isinstance(target, str) or not target:
        errs.append(f"{where}.target: ausente ou nao-string")
        return None
    if any(c in SHELL_META for c in target) or ".." in target:
        errs.append(f"{where}.target: metacaractere/traversal: {target!r}")
        return None
    if target in GNSS_NODES | SYSFS_NODES:
        if op not in ("stat", "read_metadata", "list_devices"):
            errs.append(f"{where}: op {op!r} proibida em no {target}")
        return None
    if target in DT_NODES:
        if op not in ("stat", "read_metadata", "read_dt_property"):
            errs.append(f"{where}: op {op!r} proibida em DT {target}")
        return None
    name = target[len(BY_NAME):] if target.startswith(BY_NAME) else target
    if "/" in name or name not in ALLOWED_PARTITIONS:
        errs.append(f"{where}.target: fora da allowlist: {target!r}")
        return None
    return name if name in SACRED_PARTITIONS else None


def _only(raw, allowed, where, errs):
    extra = {k for k in raw if k not in allowed}
    if extra:
        errs.append(f"{where}: campos nao permitidos p/ esta op: "
                    f"{sorted(extra)}")


def _check_op(raw, idx, errs, seen):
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
        errs.append(f"{where}.mode: deve ser ro/readonly, "
                    f"veio {raw.get('mode')!r}")
    # duplicata exata op+alvo = ambiguidade, fail-closed
    sig = (op, raw.get("target"), raw.get("driver"), raw.get("domain"),
           raw.get("interface"), raw.get("property"))
    if sig in seen:
        errs.append(f"{where}: operacao duplicada {sig!r}")
    seen.add(sig)

    if op == "probe_driver":
        _only(raw, {"op", "mode", "driver", "state", "target"}, where, errs)
        if raw.get("driver") not in ALLOWED_DRIVERS:
            errs.append(f"{where}.driver: fora da allowlist "
                        f"{raw.get('driver')!r}")
        if raw.get("state") not in DRIVER_STATES:
            errs.append(f"{where}.state: {raw.get('state')!r} nao prova "
                        "presenca/ausencia (fail-closed)")
        if "target" in raw:
            _check_target(raw["target"], op, where, errs)
        return
    if op == "list_devices":
        _only(raw, {"op", "mode", "target"}, where, errs)
        if "target" in raw:
            _check_target(raw["target"], op, where, errs)
        return
    if op == "check_power_domain":
        _only(raw, {"op", "mode", "domain", "state"}, where, errs)
        if raw.get("domain") not in POWER_DOMAINS:
            errs.append(f"{where}.domain: fora da allowlist "
                        f"{raw.get('domain')!r}")
        if raw.get("state") not in POWER_STATES:
            errs.append(f"{where}.state: {raw.get('state')!r} nao e "
                        "estado seguro provado (enabled/on/unknown=FAIL)")
        return
    if op == "check_hal_interface":
        _only(raw, {"op", "mode", "interface", "state"}, where, errs)
        if raw.get("interface") not in HAL_INTERFACES:
            errs.append(f"{where}.interface: fora da allowlist "
                        f"{raw.get('interface')!r}")
        if raw.get("state") not in DRIVER_STATES:
            errs.append(f"{where}.state: {raw.get('state')!r} nao prova "
                        "presenca/ausencia (fail-closed)")
        return
    if op == "read_firmware_version":
        _only(raw, {"op", "mode", "source", "state"}, where, errs)
        if raw.get("source") not in FIRMWARE_SOURCES:
            errs.append(f"{where}.source: fora da allowlist "
                        f"{raw.get('source')!r}")
        if raw.get("state") not in DRIVER_STATES:
            errs.append(f"{where}.state: {raw.get('state')!r} nao prova "
                        "presenca/ausencia; versao bruta nao viaja")
        return
    if op == "read_dt_property":
        _only(raw, {"op", "mode", "target", "property", "value_class"},
              where, errs)
        _check_target(raw.get("target"), op, where, errs)
        if raw.get("target") not in DT_NODES:
            errs.append(f"{where}.target: read_dt_property so em no DT")
        if raw.get("property") not in ALLOWED_DT_PROPERTIES:
            errs.append(f"{where}.property: fora da allowlist "
                        f"{raw.get('property')!r}")
        if raw.get("value_class") not in DT_VALUE_CLASSES:
            errs.append(f"{where}.value_class: {raw.get('value_class')!r} "
                        "invalida; valor bruto proibido")
        return

    # stat / read_metadata / hash_readonly
    _only(raw, {"op", "mode", "target", "hash_algo", "read_count",
                "hashes"} if op == "hash_readonly" else
          {"op", "mode", "target"}, where, errs)
    sacred = _check_target(raw.get("target"), op, where, errs)
    if op == "hash_readonly":
        name = raw.get("target")
        name = name[len(BY_NAME):] if isinstance(name, str) and \
            name.startswith(BY_NAME) else name
        if name not in ALLOWED_PARTITIONS:
            errs.append(f"{where}: hash so em particao da allowlist")
        if raw.get("hash_algo") != "sha256":
            errs.append(f"{where}.hash_algo: deve ser sha256")
        hashes = raw.get("hashes")
        if (not isinstance(hashes, list) or len(hashes) < 2 or not all(
                isinstance(h, str) and SHA256_RE.match(h) for h in hashes)):
            errs.append(f"{where}.hashes: exige >=2 sha256 hex (dupla)")
        elif len(set(hashes)) != 1:
            errs.append(f"{where}.hashes: leituras divergentes")
        rc = raw.get("read_count")
        if not isinstance(rc, int) or isinstance(rc, bool) or rc < 2:
            errs.append(f"{where}.read_count: exige inteiro >=2")
        elif isinstance(hashes, list) and rc != len(hashes):
            errs.append(f"{where}.read_count != len(hashes)")
    elif sacred and op not in ("stat", "read_metadata"):
        errs.append(f"{where}: {op!r} proibida em sagrada {sacred}")


def check(manifest):
    errs = []
    if not isinstance(manifest, dict):
        return ["manifesto: nao e objeto JSON"]
    _scan(manifest, "$", errs)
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
    for flag in FLAGS:
        if manifest.get(flag) is not False:
            errs.append(f"{flag}: deve ser false explicito (NAO-FLASHABLE)")
    if not isinstance(manifest.get("synthetic"), bool):
        errs.append("synthetic: deve ser bool explicito")
    ops = manifest.get("operations")
    if not isinstance(ops, list) or not ops:
        errs.append("operations: lista nao-vazia obrigatoria")
    elif len(ops) > MAX_OPERATIONS:
        errs.append(f"operations: excede {MAX_OPERATIONS} (fail-closed)")
    else:
        seen = set()
        for i, raw in enumerate(ops):
            _check_op(raw, i, errs, seen)
    return errs


def main(argv):
    if len(argv) != 2:
        print("FAIL uso: checker.py MANIFESTO.json")
        return 2
    try:
        raw = Path(argv[1]).read_bytes()
    except OSError as exc:
        print(f"FAIL entrada ilegivel (fail-closed): {exc}")
        return 2
    if len(raw) > MAX_MANIFEST_BYTES:
        print("FAIL manifesto excede limite de tamanho (fail-closed)")
        return 1
    try:
        manifest = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        print(f"FAIL entrada ilegivel (fail-closed): {exc}")
        return 2
    errs = check(manifest)
    if errs:
        for e in errs:
            print(f"FAIL {e}")
        return 1
    print("PASS manifesto GNSS w3 somente-leitura (NAO-FLASHABLE)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
