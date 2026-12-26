#!/usr/bin/env python3
"""Checker fail-closed binder9. Exit 0 = teto bloqueado integro."""
import json, re, sys, unicodedata
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from binder9_policy import (CENARIOS, CONFIG, CONTEXTOS, CONTRABANDO,
    CONTEXTO_KEYS, CONFIG_KEYS, CENARIO_KEYS, DEVICE, KERNEL, LANE,
    NECESSIDADE, NECESSIDADES, PROPOSTAS, SOC, TOP_KEYS, VEREDITO_TETO)

def norm(s):
    return "".join(c for c in unicodedata.normalize("NFKD", s.lower())
                   if not unicodedata.combining(c))

def strings(o):
    if isinstance(o, str): yield o
    elif isinstance(o, dict):
        for v in o.values(): yield from strings(v)
    elif isinstance(o, list):
        for v in o: yield from strings(v)

def check(d):
    e = []
    if not isinstance(d, dict): return ["raiz nao-objeto"]
    if set(d) != TOP_KEYS: e.append(f"chaves topo {sorted(set(d) ^ TOP_KEYS)}")
    if d.get("lane") != LANE: e.append("lane errada")
    if d.get("kernel") != KERNEL: e.append("kernel != 7.3")
    if d.get("device") != DEVICE or d.get("soc") != SOC: e.append("device/soc")
    if d.get("flashable") is not False: e.append("flashable != false")
    if d.get("authorizes") is not False: e.append("authorizes != false (bool)")
    if type(d.get("hw")) is not int or d.get("hw") != 0: e.append("hw != 0 int")
    if d.get("veredito") != VEREDITO_TETO: e.append("veredito acima do teto")
    if d.get("necessidade_real") not in NECESSIDADES: e.append("necessidade invalida")
    if d.get("necessidade_real") != NECESSIDADE:
        e.append("necessidade promovida sem userspace Android presente")
    if d.get("acoes_agora") != []: e.append("acoes_agora nao-vazio")
    if d.get("servicos_vivos") != []: e.append("servicos_vivos nao-vazio")
    if d.get("aplicado") is not False: e.append("aplicado != false")
    if d.get("medido") is not False: e.append("medido != false")
    ctx = d.get("contextos")
    if not isinstance(ctx, list) or len(ctx) != len(CONTEXTOS):
        e.append("contextos != 3")
    else:
        for item, (nome, dev, mgr) in zip(ctx, CONTEXTOS):
            if not isinstance(item, dict) or set(item) != CONTEXTO_KEYS:
                e.append(f"contexto {nome}: chaves"); continue
            if (item["nome"], item["dispositivo"], item["context_manager"]) != (nome, dev, mgr):
                e.append(f"contexto {nome}: identidade divergente")
            for k in ("manager_presente", "servico_vivo", "medido"):
                if item[k] is not False: e.append(f"contexto {nome}: {k} != false")
            if not isinstance(item["lacuna"], str) or not item["lacuna"].strip():
                e.append(f"contexto {nome}: lacuna vazia")
    cfg = d.get("config")
    if not isinstance(cfg, list) or len(cfg) != len(CONFIG):
        e.append("config != 4 simbolos")
    else:
        for item, (sim, prop) in zip(cfg, CONFIG):
            if not isinstance(item, dict) or set(item) != CONFIG_KEYS:
                e.append(f"config {sim}: chaves"); continue
            if item["simbolo"] != sim: e.append(f"config simbolo != {sim}")
            if item["estado"] != "nao-medido": e.append(f"config {sim}: estado")
            if item["proposto"] not in PROPOSTAS or item["proposto"] != prop:
                e.append(f"config {sim}: proposto divergente")
            if item["medido"] is not False: e.append(f"config {sim}: medido")
    cen = d.get("cenarios")
    if not isinstance(cen, list) or len(cen) != len(CENARIOS):
        e.append("cenarios != 3")
    else:
        for item, cid in zip(cen, CENARIOS):
            if not isinstance(item, dict) or set(item) != CENARIO_KEYS:
                e.append(f"cenario {cid}: chaves"); continue
            if item["id"] != cid: e.append(f"cenario id != {cid}")
            if item["presente"] is not False: e.append(f"cenario {cid}: presente")
            p = item["precondicoes"]
            if not isinstance(p, list) or not p or not all(
                    isinstance(x, str) and x.strip() for x in p):
                e.append(f"cenario {cid}: precondicoes vazias")
            if not isinstance(item["veredito_cenario"], str) or not item["veredito_cenario"].strip():
                e.append(f"cenario {cid}: veredito vazio")
    for s in strings(d):
        n = norm(s)
        for frase in CONTRABANDO:
            if frase in n: e.append(f"contrabando: {frase!r}")
        if re.search(r"\b100\.\d+\.\d+\.\d+\b|/home/|token|senha|secret", n):
            e.append("vazamento ip/caminho/segredo")
    return e

def main(argv):
    alvo = Path(argv[1]) if len(argv) > 1 else Path(__file__).parent / "matriz.json"
    try:
        d = json.loads(alvo.read_text(encoding="utf-8"))
    except Exception as ex:
        print(f"FAIL leitura: {ex}"); return 1
    erros = check(d)
    if erros:
        print("FAIL " + "; ".join(sorted(set(erros)))); return 1
    print(f"OK {LANE} teto={VEREDITO_TETO} HW=0 authorizes=false")
    return 0

if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
