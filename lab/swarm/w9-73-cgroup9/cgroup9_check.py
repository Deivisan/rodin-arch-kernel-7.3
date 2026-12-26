#!/usr/bin/env python3
"""Checker fail-closed w9-73-cgroup9 (stdlib, offline, somente leitura).

Reprova: chave extra/ausente em qualquer nivel, tipo errado (bool != int,
"false" != false), celula null preenchida, limite alegado aplicado ou nao
aplicado, numero fora da allowlist (placar/hw/cobertura), placar inflado,
cobertura divergente da recomputada e vazamento (IP/caminho-home/segredo).
"""
import json, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import cgroup9_model as m

TOP = {"schema", "lane", "kernel", "soc", "verdict", "flashable",
       "hw_percent", "authorizes", "placar", "legenda_null", "controllers",
       "delegacao", "limites", "pressao_memoria",
       "regras_nao_transferencia", "riscos", "travamento", "cobertura"}
NUM_OK = {("hw_percent",), ("placar", "provados"), ("placar", "total"),
          ("cobertura",)}
IP_RE = re.compile(r"\b\d{1,3}(?:\.\d{1,3}){3}\b")
LEAK = [IP_RE, re.compile("/" + "home" + "/"), re.compile("__pyc" + "ache__"),
        re.compile(r"(?i)token|secret|password|senha")]

class Fail(Exception):
    pass

def exact(obj, keys, where):
    if not isinstance(obj, dict) or set(obj) != set(keys):
        raise Fail(f"chaves {where}: {sorted(obj) if isinstance(obj, dict) else type(obj).__name__}")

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

def check(inv, raw=""):
    exact(inv, TOP, "topo")
    fixed = {"schema": "w9-73-cgroup9/v1", "lane": "w9-73-cgroup9",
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
    # controllers: conjunto canonico ordenado, tudo null
    if not isinstance(inv["controllers"], list) or \
            [c.get("nome") if isinstance(c, dict) else None
             for c in inv["controllers"]] != m.CONTROLLERS:
        raise Fail("controllers fora do conjunto canonico ordenado")
    for c in inv["controllers"]:
        exact(c, {"nome", "disponivel", "habilitado_subtree",
                  "evidencia_ref", "estado"}, "controller")
        if c["disponivel"] is not None or c["habilitado_subtree"] is not None \
                or c["evidencia_ref"] is not None or c["estado"] != "NAO-PROVADO":
            raise Fail(f"controller {c['nome']} alegado sem prova")
    # delegacao systemd
    d = inv["delegacao"]
    exact(d, {"celulas", "slices", "estado"}, "delegacao")
    pinned_null_cells(d["celulas"], m.DELEGACAO_CELULAS, "delegacao.celulas")
    if d["estado"] != "NAO-PROVADO":
        raise Fail("delegacao.estado")
    if not isinstance(d["slices"], list) or \
            [s.get("nome") if isinstance(s, dict) else None
             for s in d["slices"]] != m.SLICES:
        raise Fail("slices fora do conjunto canonico ordenado")
    for s in d["slices"]:
        exact(s, {"nome", "delegate", "controllers", "evidencia_ref",
                  "estado"}, "slice")
        if s["delegate"] is not None or s["controllers"] is not None \
                or s["evidencia_ref"] is not None or s["estado"] != "NAO-PROVADO":
            raise Fail(f"slice {s['nome']} delegacao alegada sem prova")
    # limites: valor null, aplicado nunca alegado (nem true nem false)
    if not isinstance(inv["limites"], list) or \
            [x.get("nome") if isinstance(x, dict) else None
             for x in inv["limites"]] != m.LIMITES:
        raise Fail("limites fora do conjunto canonico ordenado")
    for x in inv["limites"]:
        exact(x, {"nome", "valor_declarado", "aplicado", "evidencia_ref",
                  "estado"}, "limite")
        if x["valor_declarado"] is not None or x["evidencia_ref"] is not None \
                or x["estado"] != "NAO-PROVADO":
            raise Fail(f"limite {x['nome']} valor alegado sem prova")
        if x["aplicado"] != "NAO-ALEGADO":
            raise Fail(f"limite {x['nome']} aplicado alegado: {x['aplicado']!r}")
    # pressao de memoria vs zram: tudo null, sem numeros inventados
    p = inv["pressao_memoria"]
    exact(p, {"celulas", "estado", "nota"}, "pressao_memoria")
    pinned_null_cells(p["celulas"], m.PRESSAO_CELULAS, "pressao_memoria.celulas")
    if p["estado"] != "NAO-PROVADO" or "sem numeros inventados" not in str(p["nota"]):
        raise Fail("pressao_memoria estado/nota")
    # regras e riscos canonicos exatos
    if inv["regras_nao_transferencia"] != [
            {"id": i, "regra": t, "transferencia_permitida": False}
            for i, t in m.REGRAS]:
        raise Fail("regras_nao_transferencia divergem do canonico")
    if inv["riscos"] != [{"id": i, "risco": t} for i, t in m.RISCOS]:
        raise Fail("riscos divergem do canonico")
    # travamento
    t = inv["travamento"]
    exact(t, {"flip_permitido", "ok_explicito_deivison", "aplicar_limites",
              "escrever_cgroupfs", "executar_hw", "bloco_unico",
              "acao_nomeada", "data_ok"}, "travamento")
    for k in ("flip_permitido", "ok_explicito_deivison", "aplicar_limites",
              "escrever_cgroupfs", "executar_hw"):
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
        print("uso: cgroup9_check.py <inventario.json>", file=sys.stderr)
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
