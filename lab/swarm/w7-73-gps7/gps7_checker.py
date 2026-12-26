#!/usr/bin/env python3
"""Checker fail-closed GNSS w7 gps7. NAO-FLASHABLE.

Julga manifesto JSON de proposta somente-leitura sobre a superficie
de exposicao do GNSS (debug/log/SELinux/ueventd/init/coexistencia/
wakelock) no rodin (MT6899, Linux 7.3). Nao abre dispositivo, nao le
log/debugfs/particao, nao liga RF, nao coleta localizacao e nao
executa nada do manifesto. Duvida = FAIL.
Uso: gps7_checker.py MANIFESTO.json (0=PASS, 1=FAIL, 2=ilegivel).
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gps7_matrix import (  # noqa: E402
    ALLOWED_DRIVERS, ALLOWED_MODES, ALLOWED_OPS, ALLOWED_PARTITIONS,
    COEX_DOMAINS, COEX_STATES, DEBUG_STATES, DEBUG_SURFACES,
    DRIVER_STATES, FORBIDDEN_KEYS, FORBIDDEN_OPS,
    FORBIDDEN_VALUE_MARKERS, GNSS_NODES, INIT_SERVICES, INIT_STATES,
    LABEL_NODES, LOG_STATES, LOG_SURFACES, MAX_MANIFEST_BYTES,
    MAX_OPERATIONS, OP_KEYS, SACRED_PARTITIONS, SCHEMA,
    SELINUX_STATES, SYSFS_NODES, TOP_KEYS, UEVENTD_STATES,
    WAKELOCK_DOMAINS, WAKELOCK_STATES,
)

SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
IPV4_RE = re.compile(r"\b\d{1,3}(?:\.\d{1,3}){3}\b")
COORD_PAIR_RE = re.compile(
    r"-?\d{1,3}\.\d{4,}\s*,\s*-?\d{1,3}\.\d{4,}")
HOME_MARKER = "/ho" + "me/"
SHELL_META = set(";&|$`\\'\"<> \n\r\t*?[]{}()!#~")
BY_NAME = "/dev/block/by-name/"
FLAGS = ("flashable", "authorizes_flash", "authorizes_write",
         "authorizes_rf", "authorizes_location", "authorizes_network",
         "authorizes_debug", "authorizes_log_access",
         "authorizes_coexistence_change", "authorizes_service_control")


def _in(val, allowed):
    return isinstance(val, str) and val in allowed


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
                            "(localizacao/conteudo/log/identidade)")
            _scan(v, f"{path}.{k}", errs)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            _scan(v, f"{path}[{i}]", errs)
    elif isinstance(obj, str):
        low = obj.lower()
        if any(m in low for m in FORBIDDEN_VALUE_MARKERS):
            errs.append(f"{path}: valor proibido (NMEA/rede/log/flash)")
        if HOME_MARKER in low or IPV4_RE.search(obj):
            errs.append(f"{path}: caminho pessoal/endereco proibido")
        if COORD_PAIR_RE.search(obj):
            errs.append(f"{path}: par de coordenadas proibido")
        if any(ord(c) < 0x20 for c in obj):
            errs.append(f"{path}: caractere de controle proibido")


def _check_target(target, op, where, errs):
    if not isinstance(target, str) or not target:
        errs.append(f"{where}.target: ausente ou nao-string")
        return None
    if any(c in SHELL_META for c in target) or ".." in target:
        errs.append(f"{where}.target: metacaractere/traversal")
        return None
    if target in GNSS_NODES | SYSFS_NODES:
        if op not in ("stat", "read_metadata", "list_devices"):
            errs.append(f"{where}: op {op!r} proibida em no {target}")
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
    missing = allowed - set(raw) - {"target"}
    if missing:
        errs.append(f"{where}: campos obrigatorios ausentes: "
                    f"{sorted(missing)}")


def _class_op(raw, where, errs, field, allowed_values, states,
              state_err):
    _only(raw, {"op", "mode", field, "state"}, where, errs)
    if not _in(raw.get(field), allowed_values):
        errs.append(f"{where}.{field}: fora da allowlist "
                    f"{raw.get(field)!r}")
    if not _in(raw.get("state"), states):
        errs.append(f"{where}.state: {raw.get('state')!r} {state_err}")


def _check_op(raw, idx, errs, seen):
    where = f"operations[{idx}]"
    if not isinstance(raw, dict):
        errs.append(f"{where}: nao e objeto")
        return
    extra = set(raw) - OP_KEYS
    if extra:
        errs.append(f"{where}: chaves desconhecidas {sorted(extra)}")
    op = raw.get("op")
    if _in(op, FORBIDDEN_OPS):
        errs.append(f"{where}.op: operacao proibida {op!r}")
        return
    if not _in(op, ALLOWED_OPS):
        errs.append(f"{where}.op: fora da allowlist {op!r}")
        return
    if not _in(raw.get("mode"), ALLOWED_MODES):
        errs.append(f"{where}.mode: deve ser ro/readonly, "
                    f"veio {raw.get('mode')!r}")
    sig = tuple(repr(raw.get(k)) for k in
                ("op", "target", "driver", "node", "surface",
                 "service", "domain"))
    if sig in seen:
        errs.append(f"{where}: operacao duplicada {sig!r}")
    seen.add(sig)

    if op == "check_selinux_label_class":
        _class_op(raw, where, errs, "node", LABEL_NODES, SELINUX_STATES,
                  "nao prova confinamento (permissive/unlabeled=FAIL)")
        return
    if op == "check_ueventd_permission_class":
        _class_op(raw, where, errs, "node", LABEL_NODES, UEVENTD_STATES,
                  "nao prova restricao (world_*=FAIL)")
        return
    if op == "check_debug_surface":
        states = (LOG_STATES if _in(raw.get("surface"), LOG_SURFACES)
                  else DEBUG_STATES)
        _class_op(raw, where, errs, "surface", DEBUG_SURFACES, states,
                  "nao prova superficie fechada (enabled/verbose=FAIL)")
        return
    if op == "check_init_service":
        _class_op(raw, where, errs, "service", INIT_SERVICES,
                  INIT_STATES,
                  "nao prova servico parado (running/enabled=FAIL)")
        return
    if op == "check_coexistence_domain":
        _class_op(raw, where, errs, "domain", COEX_DOMAINS, COEX_STATES,
                  "nao prova isolamento (shared_active/unknown=FAIL)")
        return
    if op == "check_wakelock_surface":
        _class_op(raw, where, errs, "domain", WAKELOCK_DOMAINS,
                  WAKELOCK_STATES,
                  "nao prova ausencia (held/active=FAIL)")
        return
    if op == "probe_driver":
        _only(raw, {"op", "mode", "driver", "state"}, where, errs)
        if not _in(raw.get("driver"), ALLOWED_DRIVERS):
            errs.append(f"{where}.driver: fora da allowlist "
                        f"{raw.get('driver')!r}")
        if not _in(raw.get("state"), DRIVER_STATES):
            errs.append(f"{where}.state: {raw.get('state')!r} nao prova "
                        "presenca/ausencia (fail-closed)")
        return
    if op == "list_devices":
        _only(raw, {"op", "mode"}, where, errs)
        return

    # stat / read_metadata / hash_readonly
    _only(raw, {"op", "mode", "target", "hash_algo", "read_count",
                "hashes"} if op == "hash_readonly" else
          {"op", "mode", "target"}, where, errs)
    _check_target(raw.get("target"), op, where, errs)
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
        print("FAIL uso: gps7_checker.py MANIFESTO.json")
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
    print("PASS manifesto GNSS gps7 somente-leitura (NAO-FLASHABLE)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
