#!/usr/bin/env python3
"""Checker fail-closed mediac9. Exit 0 = teto bloqueado integro."""
import json, re, sys, unicodedata
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from mediac9_policy import (CONTRABANDO, DEVICE, ENTIDADES, ENTIDADE_KEYS,
    ENTIDADE_NULOS, INTERFACES, INTERFACE_KEYS, INTERFACE_NULOS, KERNEL,
    LANE, LINKS, LINK_KEYS, LINK_NULOS, SOC, TOP_KEYS, VEREDITO_TETO)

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
    if d.get("pipeline_alegado") is not False: e.append("pipeline alegado")
    if d.get("media_device_presente") is not False:
        e.append("media device alegado presente")
    if d.get("acoes_agora") != []: e.append("acoes_agora nao-vazio")
    if d.get("aplicado") is not False: e.append("aplicado != false")
    if d.get("medido") is not False: e.append("medido != false")
    ent = d.get("entidades")
    if not isinstance(ent, list) or len(ent) != len(ENTIDADES):
        e.append("entidades != 6")
    else:
        for item, (eid, tipo, sensor, status) in zip(ent, ENTIDADES):
            if not isinstance(item, dict) or set(item) != ENTIDADE_KEYS:
                e.append(f"entidade {eid}: chaves"); continue
            if (item["id"], item["tipo"], item["sensor"], item["status"]) != \
                    (eid, tipo, sensor, status):
                e.append(f"entidade {eid}: identidade/status divergente")
            for k in ENTIDADE_NULOS:
                if item[k] is not None: e.append(f"entidade {eid}: {k} inventado")
            for k in ("registrada", "medido"):
                if item[k] is not False: e.append(f"entidade {eid}: {k} != false")
            if not isinstance(item["lacuna"], str) or not item["lacuna"].strip():
                e.append(f"entidade {eid}: lacuna vazia")
    lnk = d.get("links")
    if not isinstance(lnk, list) or len(lnk) != len(LINKS):
        e.append("links != 5")
    else:
        for item, (orig, dest) in zip(lnk, LINKS):
            if not isinstance(item, dict) or set(item) != LINK_KEYS:
                e.append(f"link {orig}->{dest}: chaves"); continue
            if (item["origem"], item["destino"]) != (orig, dest):
                e.append(f"link {orig}->{dest}: extremos divergentes")
            for k in LINK_NULOS:
                if item[k] is not None: e.append(f"link {orig}->{dest}: {k} inventado")
            for k in ("habilitado", "verificado"):
                if item[k] is not False: e.append(f"link {orig}->{dest}: {k} != false")
            if not isinstance(item["lacuna"], str) or not item["lacuna"].strip():
                e.append(f"link {orig}->{dest}: lacuna vazia")
    itf = d.get("interfaces")
    if not isinstance(itf, list) or len(itf) != len(INTERFACES):
        e.append("interfaces != 3")
    else:
        for item, tipo in zip(itf, INTERFACES):
            if not isinstance(item, dict) or set(item) != INTERFACE_KEYS:
                e.append(f"interface {tipo}: chaves"); continue
            if item["tipo"] != tipo: e.append(f"interface {tipo}: tipo divergente")
            for k in INTERFACE_NULOS:
                if item[k] is not None: e.append(f"interface {tipo}: {k} inventado")
            for k in ("presente", "medido"):
                if item[k] is not False: e.append(f"interface {tipo}: {k} != false")
            if not isinstance(item["lacuna"], str) or not item["lacuna"].strip():
                e.append(f"interface {tipo}: lacuna vazia")
    for s in strings(d):
        n = norm(s)
        for frase in CONTRABANDO:
            if frase in n: e.append(f"contrabando: {frase!r}")
        if re.search(r"\b100\.\d+\.\d+\.\d+\b|/home/|token|senha|secret", n):
            e.append("vazamento ip/caminho/segredo")
    return e

def main(argv):
    alvo = Path(argv[1]) if len(argv) > 1 else Path(__file__).parent / "grafo.json"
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
