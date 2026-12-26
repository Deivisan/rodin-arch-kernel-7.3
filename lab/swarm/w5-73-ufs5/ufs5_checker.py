#!/usr/bin/env python3
"""Checker fail-closed UFS wave-5 (w5-73-ufs5) — rodin/MT6899, 7.3.

Julga offline a topologia declarada de LUs e o layout de particoes
do UFS: fechamento contabil, alinhamento, zonas GPT, colocacao das
particoes sagradas, simetria A/B e descritor de configuracao
travado. NAO-FLASHABLE: nao abre dispositivo, nao le particao/LUN,
nao faz query, nao executa nada do manifesto. Sem escrita em UFS em
nenhuma hipotese. Campo desconhecido, tipo errado, byte nao
contabilizado ou contradicao de layout = FAIL.
Uso: ufs5_checker.py MANIFESTO.json (exit 0=PASS, 1=FAIL, 2=ilegivel).
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ufs5_matrix import (  # noqa: E402
    ALLOWED_SOURCES, ALLOCATION_UNITS, BOOT_LUNS, BOOT_LUN_EN_RANGE,
    BOOT_ONLY, BOOT_PARTITION_OFFSET_ALIGN, CAPACITY_MAX_BYTES,
    CAPACITY_MIN_BYTES, CONFIG_LOCK_REQUIRED, ENHANCED_ALLOWED_BASES,
    FORBIDDEN_KEYS, GENERAL_LUN_MIN, GENERAL_ONLY, GPT_ZONE_BYTES,
    LU_KEYS, LU_KINDS, LU_SIZE_RANGES, MAX_ENHANCED_UNITS, MAX_GAP_BYTES,
    MAX_LOGICAL_UNITS, MAX_PARTITIONS, MIN_PARTITIONS, OPTIONAL_SLOTTED,
    PARTITION_DEFAULT_RANGE, PARTITION_KEYS, PARTITION_OFFSET_ALIGN,
    PARTITION_SIZE_ALIGN, PARTITION_SIZE_RANGES, REQUIRED_SLOTTED,
    RESERVED_MAX_BYTES, RESERVED_MIN_BYTES, RPMB_LUN, SCHEMA,
    SLOTTED_BASES, TOP_KEYS, UNSLOTTED,
)

NAME_RE = re.compile(r"^[a-z][a-z0-9_]*$")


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


def _base_and_slot(name):
    """Retorna (base, slot|None) ou (None, None) se nome fora da lista."""
    if name in UNSLOTTED:
        return name, None
    for base in SLOTTED_BASES:
        for slot in ("a", "b"):
            if name == f"{base}_{slot}":
                return base, slot
    return None, None


def _check_lus(lus, alloc, errs):
    """Valida LUs; retorna dict lun->lu utilizavel ({} se malformado)."""
    if not isinstance(lus, list) or not lus:
        errs.append("logical_units: exige lista nao-vazia")
        return {}
    if len(lus) > MAX_LOGICAL_UNITS:
        errs.append(f"logical_units: {len(lus)} acima do maximo "
                    f"{MAX_LOGICAL_UNITS}")
        return {}
    by_lun, kinds = {}, []
    ok = True
    for i, lu in enumerate(lus):
        where = f"logical_units[{i}]"
        if not isinstance(lu, dict) or set(lu) != LU_KEYS:
            errs.append(f"{where}: chaves fora do conjunto exato "
                        "(fail-closed)")
            ok = False
            continue
        lun, kind, size = lu["lun"], lu["kind"], lu["size_bytes"]
        if not _is_int(lun) or not 0 <= lun < MAX_LOGICAL_UNITS:
            errs.append(f"{where}.lun: {lun!r} invalido")
            ok = False
            continue
        if lun in by_lun:
            errs.append(f"{where}.lun: {lun} duplicado")
            ok = False
        if kind not in LU_KINDS:
            errs.append(f"{where}.kind: {kind!r} fora da allowlist")
            ok = False
            continue
        lo, hi = LU_SIZE_RANGES[kind]
        if not _is_int(size) or not lo <= size <= hi:
            errs.append(f"{where}.size_bytes: {size!r} fora de "
                        f"[{lo},{hi}] para kind={kind}")
            ok = False
        elif alloc and size % alloc:
            errs.append(f"{where}.size_bytes: {size} nao e multiplo "
                        f"da unidade de alocacao {alloc}")
            ok = False
        if not isinstance(lu["bootable"], bool):
            errs.append(f"{where}.bootable: nao e bool exato")
            ok = False
        elif lu["bootable"] != (kind == "boot"):
            errs.append(f"{where}.bootable: {lu['bootable']} "
                        f"incoerente com kind={kind}")
            ok = False
        by_lun[lun] = lu
        kinds.append(kind)
    if not ok or len(by_lun) != len(lus):
        return {}
    # Topologia canonica declarada: boot {0,1}, RPMB {2}, resto >= 3.
    boot_luns = {n for n, lu in by_lun.items() if lu["kind"] == "boot"}
    if boot_luns != set(BOOT_LUNS):
        errs.append(f"logical_units: LUs de boot {sorted(boot_luns)} "
                    f"!= {sorted(BOOT_LUNS)}")
    rpmb = [n for n, lu in by_lun.items() if lu["kind"] == "rpmb"]
    if rpmb != [RPMB_LUN]:
        errs.append(f"logical_units: RPMB em {rpmb}, esperado "
                    f"exatamente lun {RPMB_LUN}")
    if kinds.count("general") < 1:
        errs.append("logical_units: nenhuma LU general")
    if kinds.count("enhanced") > MAX_ENHANCED_UNITS:
        errs.append("logical_units: mais de uma LU enhanced")
    for n, lu in by_lun.items():
        if lu["kind"] in ("general", "enhanced") and n < GENERAL_LUN_MIN:
            errs.append(f"logical_units: {lu['kind']} no lun {n} "
                        "invade faixa boot/RPMB")
    boots = [by_lun[n]["size_bytes"] for n in sorted(boot_luns)
             if n in by_lun]
    if len(boots) == 2 and boots[0] != boots[1]:
        errs.append("logical_units: LUs de boot com tamanhos "
                    "diferentes (par assimetrico)")
    return by_lun


def _check_partitions(parts, by_lun, errs):
    if not isinstance(parts, list) or not parts:
        errs.append("partitions: exige lista nao-vazia")
        return
    if not MIN_PARTITIONS <= len(parts) <= MAX_PARTITIONS:
        errs.append(f"partitions: {len(parts)} fora de "
                    f"[{MIN_PARTITIONS},{MAX_PARTITIONS}]")
        return
    seen, usable = {}, []
    for i, part in enumerate(parts):
        where = f"partitions[{i}]"
        if not isinstance(part, dict) or set(part) != PARTITION_KEYS:
            errs.append(f"{where}: chaves fora do conjunto exato "
                        "(fail-closed)")
            continue
        name, lun = part["name"], part["lun"]
        off, size = part["offset_bytes"], part["size_bytes"]
        if not isinstance(name, str) or not NAME_RE.match(name):
            errs.append(f"{where}.name: {name!r} invalido")
            continue
        base, slot = _base_and_slot(name)
        if base is None:
            errs.append(f"{where}.name: {name!r} fora da allowlist "
                        "(slot ausente/invalido ou nome desconhecido)")
            continue
        if name in seen:
            errs.append(f"{where}.name: {name} duplicado")
            continue
        if not _is_int(lun) or lun not in by_lun:
            errs.append(f"{where}.lun: {lun!r} nao e LU declarada")
            continue
        if not _is_int(off) or off < 0 or not _is_int(size) or size <= 0:
            errs.append(f"{where}: offset/size invalidos "
                        f"({off!r}/{size!r})")
            continue
        lo, hi = PARTITION_SIZE_RANGES.get(base, PARTITION_DEFAULT_RANGE)
        if not lo <= size <= hi:
            errs.append(f"{where}.size_bytes: {size} fora de "
                        f"[{lo},{hi}] para {base}")
        if size % PARTITION_SIZE_ALIGN:
            errs.append(f"{where}.size_bytes: {size} nao alinhado a "
                        f"{PARTITION_SIZE_ALIGN}")
        kind = by_lun[lun]["kind"]
        # Colocacao sagrada.
        if kind == "rpmb":
            errs.append(f"{where}: particao {name} dentro da LU RPMB")
        if base in BOOT_ONLY and kind != "boot":
            errs.append(f"{where}: {name} fora de LU de boot")
        if base in GENERAL_ONLY and kind != "general":
            errs.append(f"{where}: {name} fora da LU general")
        if kind == "boot" and base not in BOOT_ONLY:
            errs.append(f"{where}: {name} dentro de LU de boot")
        if kind == "enhanced" and base not in ENHANCED_ALLOWED_BASES:
            errs.append(f"{where}: {name} nao pode morar em enhanced")
        # Alinhamento de offset e zonas GPT.
        align = (BOOT_PARTITION_OFFSET_ALIGN if kind == "boot"
                 else PARTITION_OFFSET_ALIGN)
        if off % align:
            errs.append(f"{where}.offset_bytes: {off} nao alinhado "
                        f"a {align}")
        lu_size = by_lun[lun]["size_bytes"]
        if kind in ("general", "enhanced"):
            if off < GPT_ZONE_BYTES:
                errs.append(f"{where}: {name} invade zona do GPT "
                            "primario")
            if off + size > lu_size - GPT_ZONE_BYTES:
                errs.append(f"{where}: {name} invade zona do GPT "
                            "de backup ou estoura a LU")
        elif off + size > lu_size:
            errs.append(f"{where}: {name} estoura a LU {lun}")
        seen[name] = part
        usable.append((lun, off, size, name, base, slot))
    if len(usable) != len(parts):
        return
    # Ordem canonica declarada: (lun, offset) estritamente crescente.
    order = [(lun, off) for lun, off, *_ in usable]
    if order != sorted(order) or len(set(order)) != len(order):
        errs.append("partitions: ordem nao canonica (lun, offset) "
                    "crescente sem empate")
    # Sobreposicao e buracos nao contabilizados por LU.
    for lun, lu in by_lun.items():
        mine = sorted((off, size, name)
                      for n, off, size, name, *_ in usable if n == lun)
        if lu["kind"] == "rpmb":
            continue
        cursor = GPT_ZONE_BYTES if lu["kind"] in ("general",
                                                  "enhanced") else 0
        for off, size, name in mine:
            if off < cursor:
                errs.append(f"partitions: {name} sobrepoe regiao "
                            f"anterior na LU {lun}")
            elif off - cursor > MAX_GAP_BYTES:
                errs.append(f"partitions: buraco de {off - cursor} "
                            f"bytes antes de {name} na LU {lun} "
                            "(regiao nao contabilizada)")
            cursor = max(cursor, off + size)
    # Pares A/B: obrigatorios presentes; opcional presente exige par;
    # par sempre mesma LU e mesmo tamanho.
    for base in sorted(REQUIRED_SLOTTED | OPTIONAL_SLOTTED):
        a, b = seen.get(f"{base}_a"), seen.get(f"{base}_b")
        if base in REQUIRED_SLOTTED and (a is None or b is None):
            errs.append(f"partitions: par obrigatorio {base}_a/_b "
                        "incompleto")
        elif (a is None) != (b is None):
            errs.append(f"partitions: {base} com um slot so")
        elif a is not None and (a["lun"] != b["lun"]
                                or a["size_bytes"] != b["size_bytes"]):
            errs.append(f"partitions: par {base}_a/_b assimetrico "
                        "(LU ou tamanho diferente)")
    # preloader em cada LU de boot, um por LU.
    for name in ("preloader", "preloader2"):
        if name not in seen:
            errs.append(f"partitions: {name} ausente")
    if "preloader" in seen and "preloader2" in seen and \
            seen["preloader"]["lun"] == seen["preloader2"]["lun"]:
        errs.append("partitions: preloader/preloader2 na mesma LU "
                    "de boot")
    # userdata: unica (duplicata ja barrada), ultima da sua LU e
    # fechando ate a zona do GPT de backup — resto nao contabilizado
    # depois dela seria regiao escondida.
    user = seen.get("userdata")
    if user is None:
        errs.append("partitions: userdata ausente")
    else:
        lun = user["lun"]
        later = [name for n, off, _s, name, *_ in usable
                 if n == lun and off > user["offset_bytes"]]
        if later:
            errs.append(f"partitions: {later} depois de userdata "
                        "na mesma LU")
        end = user["offset_bytes"] + user["size_bytes"]
        if end != by_lun[lun]["size_bytes"] - GPT_ZONE_BYTES:
            errs.append("partitions: userdata nao fecha ate a zona "
                        "do GPT de backup (resto nao contabilizado)")
    if "super" in seen and user is not None and \
            seen["super"]["lun"] == user["lun"] and \
            seen["super"]["offset_bytes"] > user["offset_bytes"]:
        errs.append("partitions: super depois de userdata")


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
    for field in ("flashable", "authorizes", "authorizes_flash",
                  "authorizes_write"):
        if manifest.get(field) is not False:
            errs.append(f"{field}: exige false exato (NAO-FLASHABLE)")
    synthetic, source = manifest.get("synthetic"), manifest.get("source")
    if not isinstance(synthetic, bool):
        errs.append("synthetic: exige bool exato")
    if source not in ALLOWED_SOURCES:
        errs.append(f"source: {source!r} fora da allowlist")
    elif isinstance(synthetic, bool) and \
            synthetic != (source == "synthetic_fixture"):
        errs.append("proveniencia incoerente: synthetic != "
                    "(source == synthetic_fixture)")
    alloc = manifest.get("allocation_unit_bytes")
    if not _is_int(alloc) or alloc not in ALLOCATION_UNITS:
        errs.append(f"allocation_unit_bytes: {alloc!r} fora da "
                    "allowlist")
        alloc = None
    total = manifest.get("total_capacity_bytes")
    if not _is_int(total) or not CAPACITY_MIN_BYTES <= total \
            <= CAPACITY_MAX_BYTES:
        errs.append(f"total_capacity_bytes: {total!r} fora da faixa")
        total = None
    reserved = manifest.get("reserved_bytes")
    if not _is_int(reserved) or not RESERVED_MIN_BYTES <= reserved \
            <= RESERVED_MAX_BYTES:
        errs.append(f"reserved_bytes: {reserved!r} fora da faixa")
        reserved = None
    elif alloc and reserved % alloc:
        errs.append("reserved_bytes: nao e multiplo da unidade de "
                    "alocacao")
    boot_en = manifest.get("bBootLunEn")
    if not _is_int(boot_en) or not BOOT_LUN_EN_RANGE[0] <= boot_en \
            <= BOOT_LUN_EN_RANGE[1]:
        errs.append(f"bBootLunEn: {boot_en!r} fora de "
                    f"{BOOT_LUN_EN_RANGE} (0 = boot LUN desabilitado)")
    lock = manifest.get("bConfigDescrLock")
    if not _is_int(lock) or lock != CONFIG_LOCK_REQUIRED:
        errs.append(f"bConfigDescrLock: {lock!r} != 1 (layout nao "
                    "congelado; descritor ainda gravavel)")
    by_lun = _check_lus(manifest.get("logical_units"), alloc, errs)
    if not by_lun:
        return errs
    # Fechamento contabil: cada byte da capacidade tem dono.
    if total is not None and reserved is not None:
        accounted = sum(lu["size_bytes"] for lu in by_lun.values()) \
            + reserved
        if accounted != total:
            errs.append(f"contabilidade: LUs+reservado={accounted} "
                        f"!= total_capacity_bytes={total}")
    _check_partitions(manifest.get("partitions"), by_lun, errs)
    return errs


def main(argv):
    if len(argv) != 2:
        print("uso: ufs5_checker.py MANIFESTO.json", file=sys.stderr)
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
    print("PASS layout LU/particoes UFS coerente (NAO-FLASHABLE; "
          "nao autoriza execucao, flash nem escrita)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
