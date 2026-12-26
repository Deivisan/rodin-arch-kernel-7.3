#!/usr/bin/env python3
"""Checker fail-closed w15-73-cma15 (stdlib, offline, somente leitura).

Reprova: chave extra/ausente em qualquer nivel, tipo errado (bool != int,
"false" != false), presenca/tamanho/valor preenchido, pool alegado
medido ou nao medido (medido/executado fora de "NAO-ALEGADO"), numero
fora da allowlist (placar/hw/cobertura), placar inflado, cobertura
divergente da recomputada e vazamento (IP/caminho-home/cache/segredo).
"""
import json, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import cma15_model as m

TOP = {"schema", "lane", "kernel", "soc", "verdict", "flashable",
       "hw_percent", "authorizes", "placar", "legenda_null", "superficies",
       "configuracao", "areas", "metricas_pool", "operacoes",
       "regras_nao_transferencia", "riscos", "travamento", "cobertura"}
NUM_OK = {("hw_percent",), ("placar", "provados"), ("placar", "total"),
          ("cobertura",)}
IP_RE = re.compile(r"\b\d{1,3}(?:\.\d{1,3}){3}\b")
LEAK = [IP_RE, re.compile("/" + "home" + "/"), re.compile("__pyc" + "ache__"),
        re.compile(r"(?i)\b(?:token|secret|password|senha)\b")]


class Fail(Exception):
    pass


def exact(obj, keys, where):
    if not isinstance(obj, dict) or set(obj) != set(keys):
        raise Fail(f"chaves {where}: "
                   f"{sorted(obj) if isinstance(obj, dict) else type(obj).__name__}")


def pinned_null_cells(celulas, canon, where):
    exact(celulas, canon, where)
    for k, v in celulas.items():
        if v is not None:
            raise Fail(f"{where}.{k} preenchida sem prova: {v!r}")


def scan_numbers(obj, path=()):
    if isinstance(obj, bool):
        return
    if isinstance(obj, (int, float)):
        if path not in NUM_OK:
            raise Fail(f"numero fora da allowlist em {'.'.join(path)}: {obj!r}")
    elif isinstance(obj, dict):
        for k, v in obj.items():
            scan_numbers(v, path + (k,))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            scan_numbers(v, path + (str(i),))


def canon_names(items, canon, where):
    if not isinstance(items, list) or \
            [x.get("nome") if isinstance(x, dict) else None
             for x in items] != canon:
        raise Fail(f"{where} fora do conjunto canonico ordenado")


def check(inv, raw=""):
    exact(inv, TOP, "topo")
    fixed = {"schema": "w15-73-cma15/v1", "lane": "w15-73-cma15",
             "kernel": "7.3", "soc": "MT6899", "verdict": "BLOCKED",
             "flashable": "NAO-FLASHABLE", "legenda_null": m.LEGENDA_NULL}
    for k, v in fixed.items():
        if inv[k] != v or not isinstance(inv[k], str):
            raise Fail(f"{k} != {v!r}")
    if type(inv["hw_percent"]) is not int or inv["hw_percent"] != 0:
        raise Fail("hw_percent deve ser int 0 (bool nao vale)")
    if inv["authorizes"] is not False:
        raise Fail("authorizes deve ser false booleano")
    exact(inv["placar"], {"provados", "total"}, "placar")
    if (type(inv["placar"]["provados"]) is not int
            or type(inv["placar"]["total"]) is not int
            or inv["placar"] != {"provados": 54, "total": 190}):
        raise Fail("placar pinado 54/190")
    # superficies: presenca/legivel/formato null, pool nunca medido alegado
    canon_names(inv["superficies"], [n for n, _ in m.SUPERFICIES],
                "superficies")
    for s, (nome, vocab) in zip(inv["superficies"], m.SUPERFICIES):
        exact(s, {"nome", "vocabulario", "presenca", "legivel",
                  "formato_confirmado", "evidencia_ref", "medido",
                  "estado"}, "superficie")
        if s["vocabulario"] != vocab:
            raise Fail(f"superficie {nome} vocabulario fora da matriz")
        for k in ("presenca", "legivel", "formato_confirmado",
                  "evidencia_ref"):
            if s[k] is not None:
                raise Fail(f"superficie {nome}.{k} alegada sem prova")
        if s["medido"] != "NAO-ALEGADO" or s["estado"] != "NAO-PROVADO":
            raise Fail(f"superficie {nome} medicao alegada: {s['medido']!r}")
    # configuracao: tudo null (nem =y nem =n nem numero)
    c = inv["configuracao"]
    exact(c, {"celulas", "estado", "nota"}, "configuracao")
    pinned_null_cells(c["celulas"], m.CONFIG_CELULAS, "configuracao.celulas")
    if c["estado"] != "NAO-PROVADO" or "presenca null" not in str(c["nota"]):
        raise Fail("configuracao estado/nota")
    # areas: presenca/tamanho/alinhamento null, sem pool medido alegado
    canon_names(inv["areas"], m.AREAS, "areas")
    for a in inv["areas"]:
        exact(a, {"nome", "presenca", "tamanho", "alinhamento",
                  "evidencia_ref", "medido", "estado"}, "area")
        for k in ("presenca", "tamanho", "alinhamento", "evidencia_ref"):
            if a[k] is not None:
                raise Fail(f"area {a['nome']}.{k} alegada sem prova")
        if a["medido"] != "NAO-ALEGADO" or a["estado"] != "NAO-PROVADO":
            raise Fail(f"area {a['nome']} medicao alegada: {a['medido']!r}")
    # metricas de pool: valor/unidade null, nenhum pool medido alegado
    canon_names(inv["metricas_pool"], m.METRICAS, "metricas_pool")
    for x in inv["metricas_pool"]:
        exact(x, {"nome", "valor", "unidade_confirmada", "evidencia_ref",
                  "medido", "estado"}, "metrica_pool")
        for k in ("valor", "unidade_confirmada", "evidencia_ref"):
            if x[k] is not None:
                raise Fail(f"metrica {x['nome']}.{k} alegada sem prova")
        if x["medido"] != "NAO-ALEGADO" or x["estado"] != "NAO-PROVADO":
            raise Fail(f"metrica {x['nome']} medicao alegada: {x['medido']!r}")
    # operacoes: desenho apenas, executado nunca alegado
    o = inv["operacoes"]
    exact(o, {"celulas", "executado", "estado", "nota"}, "operacoes")
    pinned_null_cells(o["celulas"], m.OPERACAO_CELULAS, "operacoes.celulas")
    if o["executado"] != "NAO-ALEGADO" or o["estado"] != "NAO-PROVADO" \
            or "nada alocado" not in str(o["nota"]):
        raise Fail("operacoes executado/estado/nota")
    # regras e riscos canonicos exatos
    if inv["regras_nao_transferencia"] != [
            {"id": i, "regra": t, "transferencia_permitida": False}
            for i, t in m.REGRAS]:
        raise Fail("regras_nao_transferencia divergem do canonico")
    if inv["riscos"] != [{"id": i, "risco": t} for i, t in m.RISCOS]:
        raise Fail("riscos divergem do canonico")
    # travamento
    t = inv["travamento"]
    exact(t, {"flip_permitido", "ok_explicito_deivison", "ler_pool_hw",
              "alocar_cma", "executar_hw", "bloco_unico",
              "acao_nomeada", "data_ok"}, "travamento")
    for k in ("flip_permitido", "ok_explicito_deivison", "ler_pool_hw",
              "alocar_cma", "executar_hw"):
        if t[k] is not False:
            raise Fail(f"travamento.{k} deve ser false")
    for k in ("bloco_unico", "acao_nomeada", "data_ok"):
        if t[k] is not None:
            raise Fail(f"travamento.{k} preenchido = OK forjado")
    scan_numbers(inv)
    if type(inv["cobertura"]) is not int or inv["cobertura"] != m.cobertura(inv):
        raise Fail("cobertura divergente da recomputada")
    for rx in LEAK:
        if rx.search(raw):
            raise Fail(f"vazamento no inventario: {rx.pattern}")
    return inv["cobertura"]


def load(path):
    raw = Path(path).read_text(encoding="utf-8")
    if not raw.strip():
        raise Fail("arquivo vazio")
    def no_dup(pairs):
        obj = {}
        for k, v in pairs:
            if k in obj:
                raise Fail(f"chave duplicada: {k}")
            obj[k] = v
        return obj
    inv = json.loads(raw, object_pairs_hook=no_dup)
    if not isinstance(inv, dict):
        raise Fail("topo nao e objeto")
    return inv, raw


def main(argv):
    if len(argv) != 2:
        print("uso: cma15_check.py <inventario.json>", file=sys.stderr)
        return 2
    try:
        inv, raw = load(argv[1])
        n = check(inv, raw)
    except Exception as e:  # fail-closed: qualquer erro reprova
        print(f"FAIL {e}")
        return 1
    print(f"PASS BLOCKED cobertura={n} NAO-FLASHABLE HW=0 authorizes=false")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
