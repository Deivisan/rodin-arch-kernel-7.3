#!/usr/bin/env python3
"""Checker w5-73-therm5 (stdlib, so le JSON): identidade por type.

Fail-closed, multi-erro sem fail-fast. Exit 0 PASS estrutural /
1 FAIL / 2 entrada ilegivel. PASS nunca autoriza: authorizes=false,
authorizes_flip=false, flip_blockers sempre nao-vazio, HW=0,
NAO-FLASHABLE, cooling-maps=0. Nenhuma escrita sysfs, nenhum
cooler/trip inventado: cooler presente ou cooling-map presente
falha nesta lane, mesmo com texto de "prova".
"""
import json
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from therm5_matrix import (  # noqa: E402
    CHAVE_IDENTIDADE, DECISAO_KEYS, DEVICE, FLIP_BLOCKERS, IDENTIDADE_KEYS,
    INDICE_MAX, KERNEL, LANE, MAX_BYTES, ORIGEM_SNAPSHOT, PROIBIDAS, SCHEMA,
    SNAPSHOT_KEYS, SOC, STATUS_PERMITIDO, TOP_KEYS, ZONA_KEYS,
    ZONAS_ESPERADAS)

_TYPE_RE = re.compile(r"^[a-z][a-z0-9-]*$")
_INDICE_RE = re.compile(r"^(thermal_zone|cooling_device)[0-9]+$")
_IP_RE = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
_META = set(";&|`$<>(){}[]!#~*?\\\"' \t\n")


def _bool(v):
    return isinstance(v, bool)


def _int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def _scan(obj, erros, onde="$"):
    """Chaves proibidas e conteudo proibido em qualquer profundidade."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            if not isinstance(k, str):
                erros.append(f"TIPO_INVALIDO:{onde}.chave")
                continue
            if k in PROIBIDAS:
                erros.append(f"CHAVE_PROIBIDA:{onde}.{k}")
            _scan(v, erros, f"{onde}.{k}")
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            _scan(v, erros, f"{onde}[{i}]")
    elif isinstance(obj, str):
        if ("://" in obj or obj.startswith("/") or ".." in obj
                or _IP_RE.search(obj) or any(c in _META for c in obj)):
            erros.append(f"CONTEUDO_PROIBIDO:{onde}")


def _exact(obj, keys, onde, erros):
    if not isinstance(obj, dict):
        erros.append(f"TIPO_INVALIDO:{onde}")
        return False
    for k in sorted(set(obj) - keys):
        erros.append(f"CHAVE_DESCONHECIDA:{onde}.{k}")
    for k in sorted(keys - set(obj)):
        erros.append(f"CHAVE_AUSENTE:{onde}.{k}")
    return True


def _false_bool(obj, campo, onde, erros, codigo="AUTORIZACAO_INVALIDA"):
    v = obj.get(campo)
    if not _bool(v):
        erros.append(f"TIPO_INVALIDO:{onde}.{campo}")
    elif v is not False:
        erros.append(f"{codigo}:{onde}.{campo}")


def check(m):
    erros, avisos = [], []
    if not isinstance(m, dict):
        return ["TIPO_INVALIDO:$"], avisos
    _scan(m, erros)
    _exact(m, TOP_KEYS, "$", erros)
    for campo, esperado in (("schema", SCHEMA), ("kernel", KERNEL),
                            ("device", DEVICE), ("soc", SOC), ("lane", LANE)):
        if m.get(campo) != esperado:
            erros.append(f"IDENTIDADE_INVALIDA:{campo}")
    if m.get("nao_flashable") is not True:
        erros.append("NAO_FLASHABLE_AUSENTE:nao_flashable")
    for campo in ("flashable", "authorizes", "authorizes_flip"):
        _false_bool(m, campo, "$", erros)
    if not _int(m.get("hw_prova")):
        erros.append("TIPO_INVALIDO:hw_prova")
    elif m["hw_prova"] != 0:
        erros.append("HW_PROVA_NAO_ZERO:hw_prova")

    # Cooling-maps = 0, sem excecao nesta lane; count coerente com a lista.
    maps, count = m.get("cooling_maps"), m.get("cooling_maps_count")
    if not isinstance(maps, list):
        erros.append("TIPO_INVALIDO:cooling_maps")
        maps = []
    if not _int(count):
        erros.append("TIPO_INVALIDO:cooling_maps_count")
    elif count != len(maps):
        erros.append("COOLING_COUNT_DIVERGENTE:cooling_maps_count")
    if maps:
        erros.append("COOLING_MAP_NAO_AUTORIZADO:cooling_maps")
    coolers = m.get("coolers_registrados_offline")
    if not isinstance(coolers, list):
        erros.append("TIPO_INVALIDO:coolers_registrados_offline")
    elif coolers:
        erros.append("COOLER_SEM_PROVA:coolers_registrados_offline")

    # Identidade: bind so por type; indice/alias nunca.
    ident = m.get("identidade")
    if _exact(ident, IDENTIDADE_KEYS, "identidade", erros):
        chave = ident.get("chave")
        if chave != CHAVE_IDENTIDADE:
            codigo = ("BIND_POR_INDICE" if isinstance(chave, str)
                      and _INDICE_RE.match(chave) else "CHAVE_IDENTIDADE_INVALIDA")
            erros.append(f"{codigo}:identidade.chave")
        for campo, codigo in (("indice_e_identidade", "INDICE_NAO_E_IDENTIDADE"),
                              ("bind_por_indice", "BIND_POR_INDICE"),
                              ("alias_permitido", "ALIAS_NAO_PERMITIDO")):
            _false_bool(ident, campo, "identidade", erros, codigo)
        if ident.get("snapshot_efemero") is not True:
            erros.append("SNAPSHOT_NAO_EFEMERO:identidade.snapshot_efemero")

    # Zonas: exatamente cpu/gpu-thermal, disabled, bind por type.
    zonas = m.get("zonas")
    if not isinstance(zonas, list):
        erros.append("TIPO_INVALIDO:zonas")
        zonas = []
    types, indices = [], []
    for i, z in enumerate(zonas):
        onde = f"zonas[{i}]"
        if not _exact(z, ZONA_KEYS, onde, erros):
            continue
        t = z.get("type")
        if isinstance(t, str) and _INDICE_RE.match(t):
            erros.append(f"BIND_POR_INDICE:{onde}.type")
        elif not isinstance(t, str) or not _TYPE_RE.match(t):
            erros.append(f"TYPE_NAO_CANONICO:{onde}.type")
        elif t not in ZONAS_ESPERADAS:
            erros.append(f"ZONA_DESCONHECIDA:{onde}.type")
        else:
            types.append(t)
        if z.get("status") != STATUS_PERMITIDO:
            erros.append(f"ZONA_OKAY_SEM_PROVA:{onde}.status")
        if z.get("bind") != CHAVE_IDENTIDADE:
            erros.append(f"BIND_POR_INDICE:{onde}.bind")
        _false_bool(z, "indice_estavel", onde, erros, "INDICE_NAO_ESTAVEL")
        idx = z.get("indice_snapshot")
        if not _int(idx):
            erros.append(f"TIPO_INVALIDO:{onde}.indice_snapshot")
        elif not 0 <= idx <= INDICE_MAX:
            erros.append(f"INDICE_FORA_DE_FAIXA:{onde}.indice_snapshot")
        else:
            indices.append(idx)
    for t in ZONAS_ESPERADAS:
        if types.count(t) == 0:
            erros.append(f"ZONA_AUSENTE:{t}")
        elif types.count(t) > 1:
            erros.append(f"TYPE_DUPLICADO:{t}")
    if len(indices) != len(set(indices)):
        erros.append("INDICE_SNAPSHOT_DUPLICADO:zonas")

    snap = m.get("snapshot")
    if _exact(snap, SNAPSHOT_KEYS, "snapshot", erros):
        if snap.get("origem") != ORIGEM_SNAPSHOT:
            erros.append("ORIGEM_SNAPSHOT_INVALIDA:snapshot.origem")
        _false_bool(snap, "ordem_registro_garantida", "snapshot", erros,
                    "ORDEM_NAO_GARANTIDA")
        _false_bool(snap, "snapshot_e_prova_hw", "snapshot", erros,
                    "SNAPSHOT_NAO_E_PROVA_HW")
        if snap.get("reenumeracao_possivel") is not True:
            erros.append("REENUMERACAO_NEGADA:snapshot.reenumeracao_possivel")

    decisao = m.get("decisao")
    if _exact(decisao, DECISAO_KEYS, "decisao", erros):
        for campo in DECISAO_KEYS:
            _false_bool(decisao, campo, "decisao", erros)

    if not erros:
        avisos = ["NAO-FLASHABLE HW=0 authorizes=false",
                  "cooling-maps=0 nenhum cooler/trip inventado",
                  "bind por type; indice_snapshot efemero, nao identidade"]
    return erros, avisos


def _no_dup(pairs):
    obj = {}
    for k, v in pairs:
        if k in obj:
            raise ValueError(f"chave duplicada: {k}")
        obj[k] = v
    return obj


def load_manifest(path):
    raw = pathlib.Path(path).read_bytes()
    if len(raw) > MAX_BYTES:
        raise ValueError("manifesto >256KiB")
    return json.loads(raw.decode("utf-8"), object_pairs_hook=_no_dup,
                      parse_constant=lambda c: (_ for _ in ()).throw(
                          ValueError(f"constante invalida: {c}")))


def main(argv):
    args = [a for a in argv[1:] if a != "--json"]
    if len(args) != 1:
        print(json.dumps({"ok": False, "erros": ["USO:therm5_checker.py "
                          "<manifesto.json> [--json]"], "authorizes": False,
                          "authorizes_flip": False,
                          "flip_blockers": list(FLIP_BLOCKERS)}))
        return 2
    try:
        m = load_manifest(args[0])
    except Exception as exc:  # fail-closed: ilegivel nunca passa
        print(json.dumps({"ok": False, "erros": [f"ENTRADA_ILEGIVEL:{exc}"],
                          "authorizes": False, "authorizes_flip": False,
                          "flip_blockers": list(FLIP_BLOCKERS)}))
        return 2
    erros, avisos = check(m)
    print(json.dumps({"ok": not erros, "erros": erros, "avisos": avisos,
                      "authorizes": False, "authorizes_flip": False,
                      "flip_blockers": list(FLIP_BLOCKERS)},
                     ensure_ascii=False, sort_keys=True))
    return 0 if not erros else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
