#!/usr/bin/env python3
"""Checker fail-closed UFS (w1-73-ufs) — rodin/MT6899, Linux 7.3.

Valida um manifesto JSON de proposta de inspecao somente-leitura do UFS.
NAO-FLASHABLE: nao abre dispositivo, nao le particao/LUN, nao faz query,
nao executa nada do manifesto — so julga a proposta offline. Sem escrita
em UFS em nenhuma hipotese. Qualquer duvida, campo desconhecido, tipo
errado ou operacao fora da allowlist = FAIL.
Uso: checker.py MANIFESTO.json (exit 0=PASS, 1=FAIL, 2=ilegivel).
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from matrix import (  # noqa: E402
    ALLOWED_ATTRIBUTES, ALLOWED_DESCRIPTORS, ALLOWED_DRIVERS,
    ALLOWED_MODES, ALLOWED_OPS, ALLOWED_PARTITIONS, ALLOWED_SYSFS,
    DRIVER_STATES, FORBIDDEN_KEYS, FORBIDDEN_OPS, LIFETIME_MAX, LINK_GEARS,
    LINK_LANES, LINK_RATES, OP_KEYS, PRE_EOL_MAX, SACRED_PARTITIONS,
    SCHEMA, SECTOR_SIZES, STAT_ONLY_NODES, TOP_KEYS,
)

SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
SHELL_META = set(";&|$`\\'\"<>\n\r\t *?[]{}()!#~")
BY_NAME = "/dev/block/by-name/"


def _is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def _scan_forbidden(obj, path, errs):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if not isinstance(k, str):
                errs.append(f"{path}: chave nao-string {k!r}")
                continue
            if k.lower() in FORBIDDEN_KEYS:
                errs.append(f"{path}.{k}: chave proibida (conteudo/chave)")
            _scan_forbidden(v, f"{path}.{k}", errs)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            _scan_forbidden(v, f"{path}[{i}]", errs)


def _check_target(target, op, where, errs):
    """Retorna nome da particao sagrada tocada, ou None."""
    if not isinstance(target, str) or not target:
        errs.append(f"{where}.target: ausente ou nao-string")
        return None
    if any(c in SHELL_META for c in target) or ".." in target:
        errs.append(f"{where}.target: metacaractere/traversal proibido: {target!r}")
        return None
    if target in STAT_ONLY_NODES:
        if op != "stat":
            errs.append(
                f"{where}: op {op!r} proibida em LUN cru/no de controle "
                f"{target} (so stat; query/RPMB/boot-LUN nunca)")
        return None
    if target in ALLOWED_SYSFS:
        if op not in ("stat", "read_metadata", "list_devices"):
            errs.append(f"{where}: op {op!r} proibida em sysfs {target}")
        return None
    name = target[len(BY_NAME):] if target.startswith(BY_NAME) else target
    if "/" in name or name not in ALLOWED_PARTITIONS:
        errs.append(f"{where}.target: fora da allowlist: {target!r}")
        return None
    return name if name in SACRED_PARTITIONS else None


def _check_link(raw, where, errs):
    """gear/lanes/rate: ou os tres coerentes, ou nenhum."""
    present = [k for k in ("gear", "lanes", "rate") if k in raw]
    if not present:
        return
    if len(present) != 3:
        errs.append(f"{where}: link exige gear+lanes+rate juntos")
        return
    if not _is_int(raw["gear"]) or raw["gear"] not in LINK_GEARS:
        errs.append(f"{where}.gear: fora de HS-G1..G5: {raw['gear']!r}")
    if not _is_int(raw["lanes"]) or raw["lanes"] not in LINK_LANES:
        errs.append(f"{where}.lanes: deve ser 1 ou 2: {raw['lanes']!r}")
    if raw["rate"] not in LINK_RATES:
        errs.append(f"{where}.rate: deve ser A ou B: {raw['rate']!r}")


def _check_geometry(raw, where, errs):
    present = [k for k in ("sector_size", "block_count", "capacity_bytes")
               if k in raw]
    if not present:
        return
    if len(present) != 3:
        errs.append(f"{where}: geometria exige sector_size+block_count+"
                    "capacity_bytes juntos")
        return
    ss, bc, cap = raw["sector_size"], raw["block_count"], raw["capacity_bytes"]
    if not _is_int(ss) or ss not in SECTOR_SIZES:
        errs.append(f"{where}.sector_size: deve ser 512 ou 4096: {ss!r}")
    if not _is_int(bc) or bc <= 0:
        errs.append(f"{where}.block_count: inteiro >0 obrigatorio")
    if not _is_int(cap) or cap <= 0:
        errs.append(f"{where}.capacity_bytes: inteiro >0 obrigatorio")
    elif _is_int(ss) and _is_int(bc) and ss * bc != cap:
        errs.append(f"{where}: capacity_bytes != sector_size*block_count "
                    f"({cap} != {ss}*{bc})")


def _check_health(raw, where, errs):
    if "pre_eol_info" in raw:
        v = raw["pre_eol_info"]
        if not _is_int(v) or not 0 <= v <= PRE_EOL_MAX:
            errs.append(f"{where}.pre_eol_info: 0..{PRE_EOL_MAX}: {v!r}")
    for k in ("life_time_est_a", "life_time_est_b"):
        if k in raw:
            v = raw[k]
            if not _is_int(v) or not 0 <= v <= LIFETIME_MAX:
                errs.append(f"{where}.{k}: 0..{LIFETIME_MAX}: {v!r}")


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
        errs.append(f"{where}.op: operacao proibida {op!r} (sem escrita UFS)")
        return
    if op not in ALLOWED_OPS:
        errs.append(f"{where}.op: fora da allowlist {op!r}")
        return
    if raw.get("mode") not in ALLOWED_MODES:
        errs.append(f"{where}.mode: deve ser ro/readonly, veio {raw.get('mode')!r}")
    _check_link(raw, where, errs)
    _check_geometry(raw, where, errs)
    _check_health(raw, where, errs)

    if op == "probe_driver":
        if raw.get("driver") not in ALLOWED_DRIVERS:
            errs.append(f"{where}.driver: fora da allowlist {raw.get('driver')!r}")
        if raw.get("state") not in DRIVER_STATES:
            errs.append(f"{where}.state: {raw.get('state')!r} nao prova "
                        "presenca/ausencia (fail-closed)")
        if "target" in raw:
            _check_target(raw["target"], op, where, errs)
        return

    if op == "list_devices":
        if "target" in raw:
            _check_target(raw["target"], op, where, errs)
        return

    if op == "read_descriptor":
        if raw.get("descriptor") not in ALLOWED_DESCRIPTORS:
            errs.append(f"{where}.descriptor: fora da allowlist "
                        f"{raw.get('descriptor')!r} (configuration = escrita)")
        if "target" in raw:
            _check_target(raw["target"], op, where, errs)
        return

    if op == "read_attribute":
        if raw.get("attribute") not in ALLOWED_ATTRIBUTES:
            errs.append(f"{where}.attribute: fora da allowlist "
                        f"{raw.get('attribute')!r}")
        if "value" in raw and not _is_int(raw["value"]):
            errs.append(f"{where}.value: atributo lido deve ser inteiro")
        if "target" in raw:
            _check_target(raw["target"], op, where, errs)
        return

    sacred = _check_target(raw.get("target"), op, where, errs)

    if op == "hash_readonly":
        if raw.get("hash_algo") != "sha256":
            errs.append(f"{where}.hash_algo: deve ser sha256")
        hashes = raw.get("hashes")
        if (not isinstance(hashes, list) or len(hashes) < 2
                or not all(isinstance(h, str) and SHA256_RE.match(h)
                           for h in hashes)):
            errs.append(f"{where}.hashes: exige >=2 sha256 hex (leitura dupla)")
        elif len(set(hashes)) != 1:
            errs.append(f"{where}.hashes: leituras divergentes (instavel?)")
        rc = raw.get("read_count")
        if not _is_int(rc) or rc < 2:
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
    print("PASS manifesto UFS somente-leitura (NAO-FLASHABLE, sem escrita)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
