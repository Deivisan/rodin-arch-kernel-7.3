#!/usr/bin/env python3
"""Checker w10-73-hwmon10 (stdlib, so le JSON): desenho hwmon.

Fail-closed, multi-erro sem fail-fast. Exit 0 PASS estrutural /
1 FAIL / 2 entrada ilegivel. PASS nunca autoriza:
authorizes=false, authorizes_flip=false, flip_blockers sempre
nao-vazio, HW=0, NAO-FLASHABLE, cooling-maps=0 travado.
Nenhum dispositivo hwmon registrado, nenhum canal fan/pwm,
nenhum cooler inventado, zero escrita hwmon/thermal.
"""
import json
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from hwmon10_matrix import (  # noqa: E402
    CANAIS_ESPERADOS, CANAL_KEYS, CANAL_NULL_CODIGOS, CASO_KEYS,
    CASOS_ESPERADOS, COOLER_KEYS, DECISAO_KEYS, DEVICE, ESCRITA_KEYS,
    ESTADO_CANAL, FLIP_BLOCKERS, HWMON_KEYS, KERNEL, LANE, MAX_BYTES,
    MAX_CASOS, NOME_PROPOSTO, PROIBIDAS, SCHEMA, SOC, TOP_KEYS,
    UNIDADES, VEREDITOS, classificar_unidade)

_ID_RE = re.compile(r"^[a-z][a-z0-9-]*$")
# nome hwmon de desenho: minusculas/digitos/underscore, sem hifen
# nem espaco (politica declarada; nome nao e registro nem unico)
_NOME_RE = re.compile(r"^[a-z][a-z0-9_]*$")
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


def _check_hwmon(h, erros):
    if not _exact(h, HWMON_KEYS, "hwmon", erros):
        return
    registrados, count = h.get("registrados"), h.get("registrados_count")
    if not isinstance(registrados, list):
        erros.append("TIPO_INVALIDO:hwmon.registrados")
        registrados = []
    if not _int(count):
        erros.append("TIPO_INVALIDO:hwmon.registrados_count")
    elif count != len(registrados):
        erros.append("REGISTRADOS_COUNT_DIVERGENTE:hwmon.registrados_count")
    if registrados:
        erros.append("HWMON_REGISTRADO_SEM_PROVA:hwmon.registrados")
    nome = h.get("nome_proposto")
    if not isinstance(nome, str) or not _NOME_RE.match(nome):
        erros.append("NOME_HWMON_INVALIDO:hwmon.nome_proposto")
    elif nome != NOME_PROPOSTO:
        erros.append("NOME_HWMON_DIVERGENTE:hwmon.nome_proposto")
    for campo, codigo in (
            ("nome_e_registro", "NOME_COMO_REGISTRO"),
            ("nome_e_unico", "NOME_COMO_UNICO"),
            ("bind_por_indice", "BIND_POR_INDICE_HWMON"),
            ("bind_por_label", "BIND_POR_LABEL"),
            ("label_e_identidade", "LABEL_COMO_IDENTIDADE"),
            ("indice_e_identidade", "INDICE_COMO_IDENTIDADE")):
        _false_bool(h, campo, "hwmon", erros, codigo)


def _check_canais(canais, erros):
    if not isinstance(canais, list):
        erros.append("TIPO_INVALIDO:canais")
        return
    vistos = []
    for i, c in enumerate(canais):
        onde = f"canais[{i}]"
        if not _exact(c, CANAL_KEYS, onde, erros):
            continue
        canal = c.get("canal")
        if canal not in CANAIS_ESPERADOS:
            # temp0, fan1, pwm1 e qualquer outro: canal inventado
            # (fan/pwm seria cooler disfarcado de canal de desenho)
            erros.append(f"CANAL_HWMON_INVENTADO:{onde}.canal")
        else:
            vistos.append(canal)
            if c.get("label") != CANAIS_ESPERADOS[canal]:
                erros.append(f"LABEL_DIVERGENTE:{onde}.label")
        if c.get("tipo") != "temp":
            erros.append(f"TIPO_CANAL_DIVERGENTE:{onde}.tipo")
        if c.get("unidade") != UNIDADES["temp"][0]:
            erros.append(f"UNIDADE_DIVERGENTE:{onde}.unidade")
        if not _int(c.get("escala")):
            erros.append(f"TIPO_INVALIDO:{onde}.escala")
        elif c["escala"] != 1000:
            erros.append(f"ESCALA_DIVERGENTE:{onde}.escala")
        if c.get("estado") != ESTADO_CANAL:
            erros.append(f"ESTADO_CANAL_INVALIDO:{onde}.estado")
        for campo, codigo in CANAL_NULL_CODIGOS.items():
            if c.get(campo) is not None:
                erros.append(f"{codigo}:{onde}.{campo}")
    for canal in CANAIS_ESPERADOS:
        if vistos.count(canal) == 0:
            erros.append(f"CANAL_AUSENTE:{canal}")
        elif vistos.count(canal) > 1:
            erros.append(f"CANAL_DUPLICADO:{canal}")


def _check_casos(casos, erros):
    if not isinstance(casos, list):
        erros.append("TIPO_INVALIDO:casos_unidade")
        return
    if len(casos) > MAX_CASOS:
        erros.append("CASOS_DEMAIS:casos_unidade")
    ids = []
    for i, c in enumerate(casos):
        onde = f"casos_unidade[{i}]"
        if not _exact(c, CASO_KEYS, onde, erros):
            continue
        if not isinstance(c.get("id"), str) or not _ID_RE.match(c["id"]):
            erros.append(f"ID_INVALIDO:{onde}.id")
        else:
            ids.append(c["id"])
        tipo = c.get("tipo")
        if tipo not in UNIDADES:
            erros.append(f"TIPO_UNIDADE_DESCONHECIDO:{onde}.tipo")
            continue
        if c.get("unidade_declarada") != UNIDADES[tipo][0]:
            erros.append(f"UNIDADE_DIVERGENTE:{onde}.unidade_declarada")
        if not _int(c.get("valor")):
            erros.append(f"TIPO_INVALIDO:{onde}.valor")
        veredito = c.get("veredito")
        if veredito not in VEREDITOS:
            erros.append(f"VEREDITO_DESCONHECIDO:{onde}.veredito")
        elif veredito != classificar_unidade(tipo, c.get("valor")):
            erros.append(f"VEREDITO_DIVERGENTE:{onde}.veredito")
    if len(ids) != len(set(ids)):
        erros.append("CASO_ID_DUPLICADO:casos_unidade")
    for caso in sorted(CASOS_ESPERADOS - set(ids)):
        erros.append(f"CASO_AUSENTE:{caso}")
    for caso in sorted(set(ids) - CASOS_ESPERADOS):
        erros.append(f"CASO_DESCONHECIDO:{caso}")


def _check_escrita_cooler(m, erros):
    escrita = m.get("escrita")
    if _exact(escrita, ESCRITA_KEYS, "escrita", erros):
        for campo in sorted(ESCRITA_KEYS - {"escrita_autorizada"}):
            if escrita.get(campo) is not None:
                erros.append(
                    f"ESCRITA_HWMON_SEM_AUTORIZACAO:escrita.{campo}")
        _false_bool(escrita, "escrita_autorizada", "escrita", erros,
                    "ESCRITA_HWMON_SEM_AUTORIZACAO")
    cooler = m.get("cooler")
    if _exact(cooler, COOLER_KEYS, "cooler", erros):
        for campo in ("fan_canais", "pwm_canais"):
            v = cooler.get(campo)
            if not _int(v):
                erros.append(f"TIPO_INVALIDO:cooler.{campo}")
            elif v != 0:
                erros.append(f"COOLER_INVENTADO:cooler.{campo}")
        _false_bool(cooler, "cooler_registrado", "cooler", erros,
                    "COOLER_SEM_PROVA")
        if cooler.get("cooling_device") is not None:
            erros.append("COOLER_INVENTADO:cooler.cooling_device")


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

    # Cooling-maps = 0 travado, sem excecao nesta lane.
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

    _check_hwmon(m.get("hwmon"), erros)
    _check_canais(m.get("canais"), erros)
    _check_casos(m.get("casos_unidade"), erros)
    _check_escrita_cooler(m, erros)

    decisao = m.get("decisao")
    if _exact(decisao, DECISAO_KEYS, "decisao", erros):
        for campo in DECISAO_KEYS:
            _false_bool(decisao, campo, "decisao", erros)

    if not erros:
        avisos = ["NAO-FLASHABLE HW=0 authorizes=false",
                  "cooling-maps=0 nenhum cooler inventado",
                  "hwmon em desenho: nao registrado, canais temp1/"
                  "temp2 sem leitura/crit/alarm/fault"]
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
        print(json.dumps({"ok": False, "erros": ["USO:hwmon10_checker.py "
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
