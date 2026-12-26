#!/usr/bin/env python3
"""Checker fail-closed w17-73-journal17 (stdlib, offline, somente leitura).

Reprova: chave extra/ausente em qualquer nivel, tipo errado (bool != int,
"false" != false), presenca/transacao/valor preenchido (sequencia/
tamanho_blocos/modo_journal alegados), medido/executado/replay fora de
"NAO-ALEGADO" (replay true E replay false reprovam: nenhum dos dois tem
fonte offline), numero fora da allowlist (placar/hw/cobertura), placar
inflado, cobertura divergente da recomputada e vazamento
(IP/caminho-home/cache/segredo).
"""
import json, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import journal17_modelo as m

TOP = {"schema", "lane", "kernel", "soc", "verdict", "flashable",
       "hw_percent", "authorizes", "placar", "legenda_null", "superficies",
       "configuracao", "transacoes", "metricas", "operacoes",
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
    if not isinstance(inv, dict):
        raise Fail("topo nao e objeto")
    exact(inv, TOP, "topo")
    fixed = {"schema": "w17-73-journal17/v1", "lane": "w17-73-journal17",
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
    # superficies: presenca/legivel/formato null, nada medido alegado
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
    # transacoes: presenca/sequencia/tamanho/modo null e replay
    # NAO-ALEGADO -- nenhum replay alegado, em nenhum campo
    canon_names(inv["transacoes"], m.TRANSACOES, "transacoes")
    for a in inv["transacoes"]:
        exact(a, {"nome", "presenca", "sequencia", "tamanho_blocos",
                  "modo_journal", "replay", "evidencia_ref", "medido",
                  "estado"}, "transacao")
        for k in ("presenca", "sequencia", "tamanho_blocos",
                  "modo_journal", "evidencia_ref"):
            if a[k] is not None:
                raise Fail(f"transacao {a['nome']}.{k} alegado sem prova")
        if a["replay"] != "NAO-ALEGADO":
            raise Fail(f"transacao {a['nome']} replay alegado: {a['replay']!r}")
        if a["medido"] != "NAO-ALEGADO" or a["estado"] != "NAO-PROVADO":
            raise Fail(f"transacao {a['nome']} medicao alegada: {a['medido']!r}")
    # metricas: valor/unidade null, nenhum tempo de replay medido alegado
    canon_names(inv["metricas"], m.METRICAS, "metricas")
    for x in inv["metricas"]:
        exact(x, {"nome", "valor", "unidade_confirmada", "evidencia_ref",
                  "medido", "estado"}, "metrica")
        for k in ("valor", "unidade_confirmada", "evidencia_ref"):
            if x[k] is not None:
                raise Fail(f"metrica {x['nome']}.{k} alegada sem prova")
        if x["medido"] != "NAO-ALEGADO" or x["estado"] != "NAO-PROVADO":
            raise Fail(f"metrica {x['nome']} medicao alegada: {x['medido']!r}")
    # operacoes: celulas null, executado nunca true nem false
    o = inv["operacoes"]
    exact(o, {"celulas", "executado", "estado", "nota"}, "operacoes")
    pinned_null_cells(o["celulas"], m.OPERACAO_CELULAS, "operacoes.celulas")
    if o["executado"] != "NAO-ALEGADO" or o["estado"] != "NAO-PROVADO" \
            or "sem replay alegado" not in str(o["nota"]):
        raise Fail("operacoes executado/estado/nota")
    # regras/riscos canonicos, transferencia sempre proibida
    regras = inv["regras_nao_transferencia"]
    if not isinstance(regras, list) or len(regras) != len(m.REGRAS):
        raise Fail("regras fora do conjunto canonico")
    for r, (rid, texto) in zip(regras, m.REGRAS):
        exact(r, {"id", "regra", "transferencia_permitida"}, "regra")
        if r["id"] != rid or r["regra"] != texto \
                or r["transferencia_permitida"] is not False:
            raise Fail(f"regra {rid} divergente ou transferencia liberada")
    riscos = inv["riscos"]
    if not isinstance(riscos, list) or len(riscos) != len(m.RISCOS):
        raise Fail("riscos fora do conjunto canonico")
    for r, (rid, texto) in zip(riscos, m.RISCOS):
        exact(r, {"id", "risco"}, "risco")
        if r["id"] != rid or r["risco"] != texto:
            raise Fail(f"risco {rid} divergente")
    # travamento: nenhum flip/leitura/replay/HW sem OK explicito
    # (executar_replay=false e permissao negada, nao alegacao de que
    # replay nao ocorreu)
    t = inv["travamento"]
    exact(t, {"flip_permitido", "ok_explicito_deivison",
              "ler_journal_hw", "executar_replay", "executar_hw",
              "bloco_unico", "acao_nomeada", "data_ok"}, "travamento")
    for k in ("flip_permitido", "ok_explicito_deivison",
              "ler_journal_hw", "executar_replay", "executar_hw"):
        if t[k] is not False:
            raise Fail(f"travamento.{k} deve ser false booleano")
    for k in ("bloco_unico", "acao_nomeada", "data_ok"):
        if t[k] is not None:
            raise Fail(f"travamento.{k} preenchido sem OK")
    if type(inv["cobertura"]) is not int \
            or inv["cobertura"] != m.cobertura(inv):
        raise Fail("cobertura divergente da recomputada (perguntas, nao provas)")
    scan_numbers(inv)
    for rx in LEAK:
        if rx.search(raw or json.dumps(inv, ensure_ascii=False)):
            raise Fail(f"vazamento detectado: {rx.pattern}")
    return True


def main(argv):
    path = Path(argv[1]) if len(argv) > 1 else \
        Path(__file__).resolve().parent / "inventario.json"
    try:
        raw = path.read_text(encoding="utf-8")
        check(json.loads(raw), raw)
    except Exception as e:  # fail-closed: qualquer erro reprova
        print(f"FAIL {path.name}: {e}")
        return 1
    print(f"PASS {path.name}: BLOCKED NAO-FLASHABLE HW=0 authorizes=false "
          f"placar=54/190 presenca=null sem-replay-alegado")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
