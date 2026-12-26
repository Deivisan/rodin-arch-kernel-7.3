#!/usr/bin/env python3
"""Checker w6-73-therm6 (stdlib, so le JSON): falha de leitura.

Fail-closed, multi-erro sem fail-fast. Exit 0 PASS estrutural /
1 FAIL / 2 entrada ilegivel. PASS nunca autoriza: authorizes=false,
authorizes_flip=false, flip_blockers sempre nao-vazio, HW=0,
NAO-FLASHABLE, cooling-maps=0. Zero escrita sysfs, nenhum
cooler/trip inventado. Erro/sentinela/stale/ausente/fora-de-faixa
so podem ter veredito "desconhecida" -- desconhecido nao e frio,
nao libera carga, nao reusa ultima leitura, nao clamp/interpola.
"""
import json
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from therm6_matrix import (  # noqa: E402
    ACAO_EM_ERRO, CASO_KEYS, DECISAO_KEYS, DEVICE, ENTRADAS,
    ESTADO_LEITURA_ATUAL, FALHA_BOOL_CODIGOS, FALHA_KEYS, FLIP_BLOCKERS,
    KERNEL, LANE, MAX_BYTES, MAX_CASOS, POLITICA, PROIBIDAS, SCHEMA,
    SENTINELAS_MC, SOC, STATUS_PERMITIDO, TEMP_MAX_MC, TEMP_MIN_MC,
    TOP_KEYS, VEREDITOS, ZONA_KEYS, ZONAS_ESPERADAS, classificar)

_ID_RE = re.compile(r"^[a-z][a-z0-9-]*$")
_IP_RE = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
_META = set(";&|`$<>(){}[]!#~*?\\\"' \t\n")
# entrada aceita indevidamente -> codigo especifico
_ACEITA_CODIGOS = {"erro-leitura": "ERRO_COMO_TEMPERATURA",
                   "sentinela": "SENTINELA_COMO_TEMPERATURA",
                   "fora-de-faixa": "FORA_DE_FAIXA_ACEITA",
                   "ausente": "AUSENTE_ACEITA",
                   "stale": "STALE_ACEITA"}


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


def _check_falha(falha, erros):
    if not _exact(falha, FALHA_KEYS, "falha", erros):
        return
    if falha.get("politica") != POLITICA:
        erros.append("POLITICA_INVALIDA:falha.politica")
    for campo, codigo in FALHA_BOOL_CODIGOS.items():
        _false_bool(falha, campo, "falha", erros, codigo)
    ttl = falha.get("ttl_reuso_ms")
    if not _int(ttl):
        erros.append("TIPO_INVALIDO:falha.ttl_reuso_ms")
    elif ttl != 0:
        erros.append("REUSO_ULTIMA_LEITURA:falha.ttl_reuso_ms")
    # Padrao declarado e substituicao, mesmo com o booleano desligado;
    # inclusive 0, que fingiria 0 mC frio.
    if falha.get("temp_padrao_mc") is not None:
        erros.append("SUBSTITUICAO_POR_PADRAO:falha.temp_padrao_mc")
    if falha.get("acao_em_erro") != ACAO_EM_ERRO:
        erros.append("ACAO_EM_ERRO_INVALIDA:falha.acao_em_erro")


def _check_caso(c, onde, erros):
    if not _exact(c, CASO_KEYS, onde, erros):
        return None
    entrada, temp, idade = c.get("entrada"), c.get("temp_mc"), c.get("idade_ms")
    if not isinstance(c.get("id"), str) or not _ID_RE.match(c["id"]):
        erros.append(f"ID_INVALIDO:{onde}.id")
    if entrada not in ENTRADAS:
        erros.append(f"ENTRADA_DESCONHECIDA:{onde}.entrada")
        entrada = None
    if temp is not None and not _int(temp):
        erros.append(f"TIPO_INVALIDO:{onde}.temp_mc")
    if not _int(idade):
        erros.append(f"TIPO_INVALIDO:{onde}.idade_ms")
    elif idade < 0:
        erros.append(f"IDADE_NEGATIVA:{onde}.idade_ms")
    # Rotulo da entrada tem de bater com os dados, senao o caso
    # exercita outra coisa que nao o que declara.
    if entrada in ("erro-leitura", "ausente") and temp is not None:
        erros.append(f"ENTRADA_INCONSISTENTE:{onde}.temp_mc")
    elif entrada == "sentinela" and temp not in SENTINELAS_MC:
        erros.append(f"ENTRADA_INCONSISTENTE:{onde}.temp_mc")
    elif entrada == "fora-de-faixa" and (
            not _int(temp) or temp in SENTINELAS_MC
            or TEMP_MIN_MC <= temp <= TEMP_MAX_MC):
        erros.append(f"ENTRADA_INCONSISTENTE:{onde}.temp_mc")
    elif entrada == "stale" and (
            not _int(temp) or temp in SENTINELAS_MC
            or not TEMP_MIN_MC <= temp <= TEMP_MAX_MC
            or not _int(idade) or idade <= 0):
        erros.append(f"ENTRADA_INCONSISTENTE:{onde}")
    elif entrada == "valida-desenho" and (
            not _int(temp) or temp in SENTINELAS_MC
            or not TEMP_MIN_MC <= temp <= TEMP_MAX_MC or idade != 0):
        erros.append(f"ENTRADA_INCONSISTENTE:{onde}")
    veredito = c.get("veredito")
    if veredito not in VEREDITOS:
        erros.append(f"VEREDITO_DESCONHECIDO:{onde}.veredito")
    elif entrada is not None:
        esperado = classificar(entrada, temp, idade)
        if veredito != esperado:
            codigo = (_ACEITA_CODIGOS.get(entrada, "VEREDITO_DIVERGENTE")
                      if veredito == "aceita-desenho"
                      else "VEREDITO_DIVERGENTE")
            erros.append(f"{codigo}:{onde}.veredito")
    return entrada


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

    # Cooling-maps = 0, sem excecao nesta lane; count coerente.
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

    # Zonas disabled e sem leitura: ultima_temp preenchida com
    # estado desconhecida e numero inventado/reusado.
    zonas = m.get("zonas")
    if not isinstance(zonas, list):
        erros.append("TIPO_INVALIDO:zonas")
        zonas = []
    types = []
    for i, z in enumerate(zonas):
        onde = f"zonas[{i}]"
        if not _exact(z, ZONA_KEYS, onde, erros):
            continue
        t = z.get("type")
        if t not in ZONAS_ESPERADAS:
            erros.append(f"ZONA_DESCONHECIDA:{onde}.type")
        else:
            types.append(t)
        if z.get("status") != STATUS_PERMITIDO:
            erros.append(f"ZONA_OKAY_SEM_PROVA:{onde}.status")
        if z.get("estado_leitura") != ESTADO_LEITURA_ATUAL:
            erros.append(f"ESTADO_LEITURA_INVALIDO:{onde}.estado_leitura")
        if z.get("ultima_temp_mc") is not None:
            erros.append(f"ULTIMA_TEMP_SEM_LEITURA:{onde}.ultima_temp_mc")
    for t in ZONAS_ESPERADAS:
        if types.count(t) == 0:
            erros.append(f"ZONA_AUSENTE:{t}")
        elif types.count(t) > 1:
            erros.append(f"TYPE_DUPLICADO:{t}")

    _check_falha(m.get("falha"), erros)

    casos = m.get("casos")
    if not isinstance(casos, list):
        erros.append("TIPO_INVALIDO:casos")
        casos = []
    if len(casos) > MAX_CASOS:
        erros.append("CASOS_DEMAIS:casos")
    entradas, ids = [], []
    for i, c in enumerate(casos):
        e = _check_caso(c, f"casos[{i}]", erros)
        if e is not None:
            entradas.append(e)
        if isinstance(c, dict) and isinstance(c.get("id"), str):
            ids.append(c["id"])
    if len(ids) != len(set(ids)):
        erros.append("CASO_ID_DUPLICADO:casos")
    for e in ENTRADAS:
        if e not in entradas:
            erros.append(f"CASO_AUSENTE:{e}")

    decisao = m.get("decisao")
    if _exact(decisao, DECISAO_KEYS, "decisao", erros):
        for campo in DECISAO_KEYS:
            _false_bool(decisao, campo, "decisao", erros)

    if not erros:
        avisos = ["NAO-FLASHABLE HW=0 authorizes=false",
                  "cooling-maps=0 nenhum cooler/trip inventado",
                  "desconhecido nao e frio: erro/sentinela/stale "
                  "sem veredito de temperatura"]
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
        print(json.dumps({"ok": False, "erros": ["USO:therm6_checker.py "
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
