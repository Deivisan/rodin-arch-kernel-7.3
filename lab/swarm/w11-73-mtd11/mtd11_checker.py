#!/usr/bin/env python3
"""Checker fail-closed MTD x UFS block (w11-73-mtd11) — rodin, 7.3.

Julga offline um modelo declarado de armazenamento: primario UFS
block (ufshcd-mediatek/scsi_block), presenca MTD/UBI/mtdblock
explicitamente null, contadores de erase/write/discard/format em
zero exato e operacoes apenas de classificacao/metadado ro sobre
ufs_block. NAO-FLASHABLE, HW=0, authorizes=false: nao abre
dispositivo, nao le particao/LUN, nao faz query, nao executa nada
do manifesto. Zero erase/write em qualquer hipotese. Campo
desconhecido, tipo errado ou modelo MTD declarado = FAIL.
Uso: mtd11_checker.py MANIFESTO.json (exit 0=PASS, 1=FAIL, 2=ilegivel).
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mtd11_matrix import (  # noqa: E402
    ALLOWED_OPS, ALLOWED_PARTITIONS, ALLOWED_SOURCES, BLOCK_CLASS,
    CONFIG_KEYS, COUNTER_KEYS, DEVICE, FALSE_EXACT_FIELDS,
    FORBIDDEN_KEYS, FORBIDDEN_OPS, HOST_DRIVER, HW_EVIDENCE_REQUIRED,
    KERNEL, MAX_OPERATIONS, MAX_PARTITIONS, MTD_CONFIG_FIELDS,
    NULL_PRESENCE_FIELDS, OPERATION_KEYS, OPERATION_MODE,
    OPERATION_TARGET_KIND, PARTITION_KEYS, PARTITION_KIND,
    PRIMARY_KIND, SCHEMA, SOC, STORAGE_KEYS, TOP_KEYS,
    UFS_CONFIG_VALUES, ZERO_COUNT_FIELDS,
)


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


def _exact_section(manifest, name, keys, errs):
    sec = manifest.get(name)
    if not isinstance(sec, dict) or set(sec) != keys:
        errs.append(f"{name}: exige objeto com chaves exatas "
                    f"{sorted(keys)} (fail-closed)")
        return None
    return sec


def _check_header(m, errs):
    if m.get("schema") != SCHEMA:
        errs.append(f"schema: {m.get('schema')!r} != {SCHEMA!r}")
    if m.get("kernel") != KERNEL:
        errs.append(f"kernel: {m.get('kernel')!r} != {KERNEL!r}")
    if m.get("device") != DEVICE:
        errs.append(f"device: {m.get('device')!r} != {DEVICE!r}")
    if m.get("soc") != SOC:
        errs.append(f"soc: {m.get('soc')!r} != {SOC!r}")
    if m.get("nao_flashable") is not True:
        errs.append("nao_flashable: exige true exato (NAO-FLASHABLE)")
    for field in FALSE_EXACT_FIELDS:
        if m.get(field) is not False:
            errs.append(f"{field}: exige false exato "
                        "(0/'false' nao contam)")
    hw = m.get("hw_evidence")
    if not _is_int(hw) or hw != HW_EVIDENCE_REQUIRED:
        errs.append(f"hw_evidence: {hw!r} != 0 exato (HW=0)")
    synthetic = m.get("synthetic")
    source = m.get("source")
    if not isinstance(synthetic, bool) or source not in ALLOWED_SOURCES:
        errs.append("proveniencia: synthetic bool e source da allowlist")
    elif synthetic != (source == "synthetic_fixture"):
        errs.append("proveniencia incoerente: synthetic=true se e "
                    "somente se source=synthetic_fixture")


def _check_storage(sec, errs):
    if sec is None:
        return
    if sec["primary_kind"] != PRIMARY_KIND:
        errs.append(f"storage.primary_kind: {sec['primary_kind']!r} "
                    f"!= {PRIMARY_KIND!r} (rodin e UFS block, nao MTD)")
    if sec["host_driver"] != HOST_DRIVER:
        errs.append(f"storage.host_driver: {sec['host_driver']!r} "
                    f"!= {HOST_DRIVER!r}")
    if sec["block_class"] != BLOCK_CLASS:
        errs.append(f"storage.block_class: {sec['block_class']!r} "
                    f"!= {BLOCK_CLASS!r}")
    for field in NULL_PRESENCE_FIELDS:
        if sec[field] is not None:
            errs.append(f"storage.{field}: {sec[field]!r} != null "
                        "exato (presenca MTD/UBI/mtdblock e null; "
                        "false/0/'absent' nao contam)")
    for field in ZERO_COUNT_FIELDS:
        v = sec[field]
        if not _is_int(v) or v != 0:
            errs.append(f"storage.{field}: {v!r} != 0 exato "
                        "(int estrito; bool nao conta)")


def _check_config(sec, errs):
    if sec is None:
        return
    if sec["CONFIG_SCSI_UFS_MEDIATEK"] not in UFS_CONFIG_VALUES:
        errs.append("config.CONFIG_SCSI_UFS_MEDIATEK: "
                    f"{sec['CONFIG_SCSI_UFS_MEDIATEK']!r} fora de "
                    f"{sorted(UFS_CONFIG_VALUES)}")
    for field in MTD_CONFIG_FIELDS:
        if sec[field] is not None:
            errs.append(f"config.{field}: {sec[field]!r} != null "
                        "exato (simbolo MTD com presenca null; "
                        "y/m/n declaram modelo MTD)")


def _check_counters(sec, errs):
    if sec is None:
        return
    for field in sorted(COUNTER_KEYS):
        v = sec[field]
        if not _is_int(v) or v != 0:
            errs.append(f"counters.{field}: {v!r} != 0 exato "
                        "(zero erase/write/discard/format, sempre)")


def _check_operations(ops, errs):
    if not isinstance(ops, list) or len(ops) > MAX_OPERATIONS:
        errs.append(f"operations: exige lista de ate {MAX_OPERATIONS}")
        return
    seen = set()
    for i, item in enumerate(ops):
        where = f"operations[{i}]"
        if not isinstance(item, dict) or set(item) != OPERATION_KEYS:
            errs.append(f"{where}: exige chaves exatas "
                        f"{sorted(OPERATION_KEYS)} (sem caminho/alvo)")
            continue
        op = item["op"]
        if op in FORBIDDEN_OPS:
            errs.append(f"{where}.op: {op!r} proibida "
                        "(zero erase/write; MTD/UBI/query fora)")
        elif op not in ALLOWED_OPS:
            errs.append(f"{where}.op: {op!r} fora da allowlist "
                        f"{sorted(ALLOWED_OPS)}")
        if item["target_kind"] != OPERATION_TARGET_KIND:
            errs.append(f"{where}.target_kind: "
                        f"{item['target_kind']!r} != "
                        f"{OPERATION_TARGET_KIND!r} (alvo MTD nao existe)")
        if item["mode"] != OPERATION_MODE:
            errs.append(f"{where}.mode: {item['mode']!r} != 'ro'")
        key = (op, item["target_kind"], item["mode"])
        if key in seen:
            errs.append(f"{where}: operacao duplicada {key!r}")
        seen.add(key)


def _check_partitions(parts, errs):
    if not isinstance(parts, list) or len(parts) > MAX_PARTITIONS:
        errs.append(f"partitions: exige lista de ate {MAX_PARTITIONS}")
        return
    seen = set()
    for i, item in enumerate(parts):
        where = f"partitions[{i}]"
        if not isinstance(item, dict) or set(item) != PARTITION_KEYS:
            errs.append(f"{where}: exige chaves exatas "
                        f"{sorted(PARTITION_KEYS)} "
                        "(sem geometria MTD/caminho)")
            continue
        name = item["name"]
        if name not in ALLOWED_PARTITIONS:
            errs.append(f"{where}.name: {name!r} fora da allowlist")
        if item["kind"] != PARTITION_KIND:
            errs.append(f"{where}.kind: {item['kind']!r} != "
                        f"{PARTITION_KIND!r} "
                        "(particao de LUN UFS, nao particao MTD)")
        if name in seen:
            errs.append(f"{where}: particao duplicada {name!r}")
        seen.add(name)


def validar(manifest):
    """Retorna lista de erros; vazia = PASS. Fail-closed em tudo."""
    if not isinstance(manifest, dict):
        return ["manifesto: exige objeto JSON"]
    errs = []
    if set(manifest) != TOP_KEYS:
        errs.append(f"topo: chaves exatas {sorted(TOP_KEYS)} "
                    f"(faltam {sorted(TOP_KEYS - set(manifest))}, "
                    f"sobram {sorted(set(manifest) - TOP_KEYS)})")
    _scan_forbidden(manifest, "$", errs)
    _check_header(manifest, errs)
    _check_storage(_exact_section(manifest, "storage", STORAGE_KEYS,
                                  errs), errs)
    _check_config(_exact_section(manifest, "config", CONFIG_KEYS,
                                 errs), errs)
    _check_counters(_exact_section(manifest, "counters", COUNTER_KEYS,
                                   errs), errs)
    _check_operations(manifest.get("operations"), errs)
    _check_partitions(manifest.get("partitions"), errs)
    return errs


def main(argv):
    if len(argv) != 2:
        print("uso: mtd11_checker.py MANIFESTO.json", file=sys.stderr)
        return 2
    try:
        manifest = json.loads(Path(argv[1]).read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        print(f"FAIL ilegivel: {exc}")
        return 2
    errs = validar(manifest)
    if errs:
        for err in errs:
            print(f"FAIL {err}")
        return 1
    print("PASS w11-73-mtd11 (NAO-FLASHABLE, HW=0, MTD null, "
          "zero erase/write)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
