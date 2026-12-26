#!/usr/bin/env python3
"""Checker fail-closed UFS wave-4 (w4-73-ufs4) — rodin/MT6899, 7.3.

Julga offline a coerencia temporal de uma serie de snapshots de
estado do UFS. NAO-FLASHABLE: nao abre dispositivo, nao le
particao/LUN, nao faz query, nao executa nada do manifesto. Sem
escrita em UFS em nenhuma hipotese. Campo desconhecido, tipo
errado, quebra de encadeamento ou contradicao temporal = FAIL.
Uso: ufs4_checker.py MANIFESTO.json (exit 0=PASS, 1=FAIL, 2=ilegivel).
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ufs4_matrix import (  # noqa: E402
    ACTIVE_SLOTS, BKOPS_RANGE, BOOT_LUN_RANGE, CAPACITY_MAX_BYTES,
    CAPACITY_MIN_BYTES, CONFIG_LOCK_RANGE, EPOCH_MAX, EPOCH_MIN,
    ERROR_FIELDS, ERROR_MAX_STEP, EXCEPTION_KNOWN_MASK,
    EXC_PERF_THROTTLING, EXC_SYNC_WB_FLUSH, EXC_TOO_HIGH_TEMP,
    EXC_TOO_LOW_TEMP, EXC_URGENT_BKOPS, FORBIDDEN_KEYS,
    GENESIS_PREV_DIGEST, IMMUTABLE_FIELDS, LIFETIME_AB_MAX_DIFF,
    LIFETIME_MAX, LIFETIME_MAX_STEP, LINK_GEARS, LINK_LANES,
    LINK_RATES, MAX_GAP_SECONDS, MAX_SNAPSHOTS, MONOTONIC_FIELDS,
    PRE_EOL_MAX, PRE_EOL_MAX_STEP, SCHEMA, SECTOR_SIZES,
    SNAPSHOT_KEYS, ALLOWED_SOURCES, TEMP_HIGH_C, TEMP_HIGH_FORCED_C,
    TEMP_LOW_C, TEMP_LOW_FORCED_C, TEMP_MAX_STEP_C, TEMP_RANGE_C,
    TEMP_THROTTLE_MIN_C, TOP_KEYS,
)

SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
INT_RANGES = {
    "pre_eol_info": (0, PRE_EOL_MAX),
    "life_time_est_a": (0, LIFETIME_MAX),
    "life_time_est_b": (0, LIFETIME_MAX),
    "bBootLunEn": BOOT_LUN_RANGE,
    "bConfigDescrLock": CONFIG_LOCK_RANGE,
    "bkops_status": BKOPS_RANGE,
    "temperature_c": TEMP_RANGE_C,
    "exception_event_status": (0, 0xFFFF),
    "err_phy": (0, 2**32 - 1),
    "err_link": (0, 2**32 - 1),
    "err_protocol": (0, 2**32 - 1),
    "capacity_bytes": (CAPACITY_MIN_BYTES, CAPACITY_MAX_BYTES),
    "block_count": (1, 2**63 - 1),
    "captured_at_epoch": (EPOCH_MIN, EPOCH_MAX),
}
STEP_LIMITS = {
    "pre_eol_info": PRE_EOL_MAX_STEP,
    "life_time_est_a": LIFETIME_MAX_STEP,
    "life_time_est_b": LIFETIME_MAX_STEP,
    **{f: ERROR_MAX_STEP for f in ERROR_FIELDS},
}


def _is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def _scan_forbidden(obj, path, errs):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if not isinstance(k, str):
                errs.append(f"{path}: chave nao-string {k!r}")
                continue
            if k.lower() in FORBIDDEN_KEYS:
                errs.append(f"{path}.{k}: chave proibida")
            _scan_forbidden(v, f"{path}.{k}", errs)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            _scan_forbidden(v, f"{path}[{i}]", errs)


def _check_snapshot(snap, where, errs):
    """Valida um snapshot isolado; retorna True se tipos basicos ok."""
    if not isinstance(snap, dict):
        errs.append(f"{where}: nao e objeto")
        return False
    keys = set(snap)
    if keys != SNAPSHOT_KEYS:
        errs.append(f"{where}: chaves {sorted(keys ^ SNAPSHOT_KEYS)} "
                    "faltando/sobrando (fail-closed)")
        return False
    ok = True
    for field, (lo, hi) in INT_RANGES.items():
        v = snap[field]
        if not _is_int(v) or not lo <= v <= hi:
            errs.append(f"{where}.{field}: {v!r} fora de [{lo},{hi}]")
            ok = False
    if not _is_int(snap["seq"]) or snap["seq"] < 1:
        errs.append(f"{where}.seq: {snap['seq']!r} invalido")
        ok = False
    if snap["sector_size"] not in SECTOR_SIZES or \
            not _is_int(snap["sector_size"]):
        errs.append(f"{where}.sector_size: {snap['sector_size']!r}")
        ok = False
    if snap["gear"] not in LINK_GEARS or not _is_int(snap["gear"]):
        errs.append(f"{where}.gear: {snap['gear']!r} fora de HS-G1..G5")
        ok = False
    if snap["lanes"] not in LINK_LANES or not _is_int(snap["lanes"]):
        errs.append(f"{where}.lanes: {snap['lanes']!r}")
        ok = False
    if snap["rate"] not in LINK_RATES:
        errs.append(f"{where}.rate: {snap['rate']!r}")
        ok = False
    if snap["active_slot"] not in ACTIVE_SLOTS:
        errs.append(f"{where}.active_slot: {snap['active_slot']!r}")
        ok = False
    for field in ("digest", "prev_digest"):
        if not isinstance(snap[field], str) or \
                not SHA256_RE.match(snap[field]):
            errs.append(f"{where}.{field}: nao e sha256 hex minusculo")
            ok = False
    if not isinstance(snap["wb_flush_needed"], bool):
        errs.append(f"{where}.wb_flush_needed: nao e bool exato")
        ok = False
    if not ok:
        return False
    # Geometria fecha e capacidade e do dispositivo inteiro.
    if snap["sector_size"] * snap["block_count"] != snap["capacity_bytes"]:
        errs.append(f"{where}: geometria nao fecha "
                    "(sector_size*block_count != capacity_bytes)")
    if abs(snap["life_time_est_a"] - snap["life_time_est_b"]) \
            > LIFETIME_AB_MAX_DIFF:
        errs.append(f"{where}: life_time_est_a/b divergem demais")
    # Bits de excecao: so conhecidos, e coerentes com os campos.
    exc = snap["exception_event_status"]
    if exc & ~EXCEPTION_KNOWN_MASK:
        errs.append(f"{where}.exception_event_status: bit desconhecido "
                    f"em {exc:#x}")
    if bool(exc & EXC_SYNC_WB_FLUSH) != snap["wb_flush_needed"]:
        errs.append(f"{where}: SYNC_WB_FLUSH != wb_flush_needed")
    if (exc & EXC_URGENT_BKOPS) and snap["bkops_status"] < 2:
        errs.append(f"{where}: URGENT_BKOPS com bkops_status < 2")
    if snap["bkops_status"] >= 2 and not (exc & EXC_URGENT_BKOPS):
        errs.append(f"{where}: bkops urgente sem bit URGENT_BKOPS")
    temp = snap["temperature_c"]
    if (exc & EXC_TOO_HIGH_TEMP) and temp < TEMP_HIGH_C:
        errs.append(f"{where}: TOO_HIGH_TEMP com temp {temp}C")
    if temp >= TEMP_HIGH_FORCED_C and not (exc & EXC_TOO_HIGH_TEMP):
        errs.append(f"{where}: temp {temp}C sem TOO_HIGH_TEMP")
    if (exc & EXC_TOO_LOW_TEMP) and temp > TEMP_LOW_C:
        errs.append(f"{where}: TOO_LOW_TEMP com temp {temp}C")
    if temp <= TEMP_LOW_FORCED_C and not (exc & EXC_TOO_LOW_TEMP):
        errs.append(f"{where}: temp {temp}C sem TOO_LOW_TEMP")
    if (exc & EXC_PERF_THROTTLING) and temp < TEMP_THROTTLE_MIN_C:
        errs.append(f"{where}: PERFORMANCE_THROTTLING com temp {temp}C")
    if (exc & EXC_TOO_HIGH_TEMP) and (exc & EXC_TOO_LOW_TEMP):
        errs.append(f"{where}: TOO_HIGH e TOO_LOW simultaneos")
    return True


def _check_series(snaps, errs):
    if snaps[0]["prev_digest"] != GENESIS_PREV_DIGEST:
        errs.append("snapshots[0].prev_digest: primeiro snapshot "
                    "exige prev genesis (zeros)")
    seen = set()
    for i, snap in enumerate(snaps):
        where = f"snapshots[{i}]"
        if snap["seq"] != i + 1:
            errs.append(f"{where}.seq: esperado {i + 1}, "
                        f"veio {snap['seq']} (buraco/reordenacao)")
        if snap["digest"] in seen:
            errs.append(f"{where}.digest: duplicado (replay)")
        seen.add(snap["digest"])
        if snap["digest"] == snap["prev_digest"]:
            errs.append(f"{where}: digest == prev_digest (auto-referencia)")
        if i == 0:
            continue
        prev = snaps[i - 1]
        if snap["prev_digest"] != prev["digest"]:
            errs.append(f"{where}.prev_digest: nao encadeia no "
                        "digest anterior")
        gap = snap["captured_at_epoch"] - prev["captured_at_epoch"]
        if gap <= 0:
            errs.append(f"{where}.captured_at_epoch: tempo nao avanca "
                        f"(gap {gap}s)")
        elif gap > MAX_GAP_SECONDS:
            errs.append(f"{where}.captured_at_epoch: vao de {gap}s "
                        "acima do limite da serie")
        for field in IMMUTABLE_FIELDS:
            if snap[field] != prev[field]:
                errs.append(f"{where}.{field}: imutavel mudou "
                            f"{prev[field]!r} -> {snap[field]!r} sem "
                            "operacao declarada")
        for field in MONOTONIC_FIELDS:
            if snap[field] < prev[field]:
                errs.append(f"{where}.{field}: regrediu "
                            f"{prev[field]} -> {snap[field]} "
                            "(rejuvenescimento/reset nao declarado)")
            elif field in STEP_LIMITS and \
                    snap[field] - prev[field] > STEP_LIMITS[field]:
                errs.append(f"{where}.{field}: salto "
                            f"{prev[field]} -> {snap[field]} acima "
                            "do passo maximo por snapshot")
        if abs(snap["temperature_c"] - prev["temperature_c"]) \
                > TEMP_MAX_STEP_C:
            errs.append(f"{where}.temperature_c: salto termico "
                        f"{prev['temperature_c']} -> "
                        f"{snap['temperature_c']}C implausivel")


def check(manifest):
    """Retorna lista de erros; vazia = PASS (nunca autoriza nada)."""
    errs = []
    if not isinstance(manifest, dict):
        return ["manifesto: nao e objeto JSON"]
    _scan_forbidden(manifest, "manifest", errs)
    keys = set(manifest)
    if keys != TOP_KEYS:
        errs.append(f"manifest: chaves {sorted(keys ^ TOP_KEYS)} "
                    "faltando/sobrando (fail-closed)")
    if manifest.get("schema") != SCHEMA:
        errs.append(f"schema: esperado {SCHEMA!r}")
    if manifest.get("kernel") != "7.3":
        errs.append("kernel: esperado '7.3'")
    if manifest.get("device") != "rodin":
        errs.append("device: esperado 'rodin'")
    if manifest.get("soc") != "mt6899":
        errs.append("soc: esperado 'mt6899'")
    for field in ("flashable", "authorizes_flash", "authorizes_write"):
        if manifest.get(field) is not False:
            errs.append(f"{field}: exige false exato (NAO-FLASHABLE)")
    synthetic = manifest.get("synthetic")
    source = manifest.get("source")
    if not isinstance(synthetic, bool):
        errs.append("synthetic: exige bool exato")
    if source not in ALLOWED_SOURCES:
        errs.append(f"source: {source!r} fora da allowlist")
    elif isinstance(synthetic, bool) and \
            synthetic != (source == "synthetic_fixture"):
        errs.append("proveniencia incoerente: synthetic != "
                    "(source == synthetic_fixture)")
    snaps = manifest.get("snapshots")
    if not isinstance(snaps, list) or not snaps:
        errs.append("snapshots: exige lista nao-vazia")
        return errs
    if len(snaps) > MAX_SNAPSHOTS:
        errs.append(f"snapshots: {len(snaps)} acima do maximo "
                    f"{MAX_SNAPSHOTS}")
        return errs
    usable = []
    for i, snap in enumerate(snaps):
        if _check_snapshot(snap, f"snapshots[{i}]", errs):
            usable.append(snap)
    # Serie so e julgada se todos os snapshots sao bem-formados;
    # snapshot malformado ja e FAIL, nao mascarar com erro em cascata.
    if len(usable) == len(snaps):
        _check_series(snaps, errs)
    return errs


def main(argv):
    if len(argv) != 2:
        print("uso: ufs4_checker.py MANIFESTO.json", file=sys.stderr)
        return 2
    try:
        manifest = json.loads(Path(argv[1]).read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        print(f"FAIL ilegivel: {exc}")
        return 2
    errs = check(manifest)
    if errs:
        for err in errs:
            print(f"FAIL {err}")
        return 1
    print("PASS serie temporal UFS coerente (NAO-FLASHABLE; "
          "nao autoriza execucao, flash nem escrita)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
