#!/usr/bin/env python3
"""Checker fail-closed de rede (w1-73-net).

Valida um manifesto JSON de proposta de inspecao somente-leitura da
rede do rodin (MT6899, Linux 7.3): CCMNI, WLAN/CONNINFRA, tethering
USB. NAO-FLASHABLE: nao abre socket/dispositivo, nao executa nada do
manifesto — so julga a proposta. Qualquer duvida, campo desconhecido,
tipo errado, interface fora da allowlist ou operacao que mude estado
de rede = FAIL. Uso: checker.py MANIFESTO.json (exit 0=PASS, 1=FAIL,
2=entrada ilegivel/ausente, tambem fail-closed).
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from matrix import (  # noqa: E402
    ALLOWED_COUNTERS, ALLOWED_DRIVERS, ALLOWED_INTERFACES, ALLOWED_MODES,
    ALLOWED_OPS, ALLOWED_PROC, DRIVER_STATES, FORBIDDEN_KEYS,
    FORBIDDEN_OPS, LINK_STATES, MTU_MAX, MTU_MIN, OP_KEYS, SCHEMA,
    SYSFS_PREFIX, TOP_KEYS,
)

SHELL_META = set(";&|$`\\'\"<>\n\r\t *?[]{}()!#~")


def _scan_forbidden(obj, path, errs):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if not isinstance(k, str):
                errs.append(f"{path}: chave nao-string {k!r}")
                continue
            if k.lower() in FORBIDDEN_KEYS:
                errs.append(f"{path}.{k}: chave proibida (identidade/conteudo)")
            _scan_forbidden(v, f"{path}.{k}", errs)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            _scan_forbidden(v, f"{path}[{i}]", errs)


def _check_target(target, where, errs):
    """Alvo valido: interface da allowlist, sysfs dela ou proc da lista."""
    if not isinstance(target, str) or not target:
        errs.append(f"{where}.target: ausente ou nao-string")
        return
    if any(c in SHELL_META for c in target) or ".." in target:
        errs.append(f"{where}.target: metacaractere/traversal proibido: {target!r}")
        return
    if target in ALLOWED_INTERFACES or target in ALLOWED_PROC:
        return
    if target.startswith(SYSFS_PREFIX):
        rest = target[len(SYSFS_PREFIX):]
        iface, _, leaf = rest.partition("/")
        if iface in ALLOWED_INTERFACES and leaf in ("", "mtu", "operstate",
                                                   "statistics"):
            return
    errs.append(f"{where}.target: fora da allowlist: {target!r}")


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
        errs.append(f"{where}.mode: deve ser ro/readonly, veio {raw.get('mode')!r}")
    key = (op, raw.get("target"), raw.get("driver"))
    if key in seen:
        errs.append(f"{where}: operacao duplicada {key!r}")
    seen.add(key)

    if "mtu" in raw:
        mtu = raw["mtu"]
        if (not isinstance(mtu, int) or isinstance(mtu, bool)
                or not MTU_MIN <= mtu <= MTU_MAX):
            errs.append(f"{where}.mtu: inteiro em [{MTU_MIN},{MTU_MAX}], veio {mtu!r}")

    if op == "probe_driver":
        if raw.get("driver") not in ALLOWED_DRIVERS:
            errs.append(f"{where}.driver: fora da allowlist {raw.get('driver')!r}")
        if raw.get("state") not in DRIVER_STATES:
            errs.append(f"{where}.state: {raw.get('state')!r} nao prova "
                        "presenca/ausencia (fail-closed)")
        if "target" in raw:
            _check_target(raw["target"], where, errs)
        return
    if op == "list_interfaces":
        if "target" in raw:
            _check_target(raw["target"], where, errs)
        return

    _check_target(raw.get("target"), where, errs)
    if op == "link_state" and raw.get("state") not in LINK_STATES:
        errs.append(f"{where}.state: {raw.get('state')!r} nao prova up/down "
                    "(fail-closed)")
    if op == "read_counters":
        counters = raw.get("counters")
        if not isinstance(counters, dict) or not counters:
            errs.append(f"{where}.counters: objeto nao-vazio obrigatorio")
        else:
            bad = set(counters) - ALLOWED_COUNTERS
            if bad:
                errs.append(f"{where}.counters: fora da allowlist {sorted(bad)}")
            for name, val in counters.items():
                if not isinstance(val, int) or isinstance(val, bool) or val < 0:
                    errs.append(f"{where}.counters.{name}: inteiro >=0, veio {val!r}")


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
    for flag in ("flashable", "authorizes_flash", "authorizes_write",
                 "authorizes_network_change"):
        # bool exato: 0/""/None nao contam como False declarado.
        if manifest.get(flag) is not False:
            errs.append(f"{flag}: deve ser false explicito (NAO-FLASHABLE)")
    if not isinstance(manifest.get("synthetic"), bool):
        errs.append("synthetic: deve ser bool explicito")
    ops = manifest.get("operations")
    if not isinstance(ops, list) or not ops:
        errs.append("operations: lista nao-vazia obrigatoria")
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
        manifest = json.loads(Path(argv[1]).read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        print(f"FAIL entrada ilegivel (fail-closed): {exc}")
        return 2
    errs = check(manifest)
    if errs:
        for e in errs:
            print(f"FAIL {e}")
        return 1
    print("PASS manifesto de rede somente-leitura (NAO-FLASHABLE)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
