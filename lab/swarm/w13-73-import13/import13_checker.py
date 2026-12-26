#!/usr/bin/env python3
"""Checker fail-closed w13-73-import13. Exit 0 teto, 1 bloqueado, 2 leitura.
NAO-FLASHABLE, HW=0, authorizes=false invariantes. Nao copia nada."""
import json, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from import13_plan import (SCHEMA, KERNEL, DEVICE, SOC, TOP_KEYS, PRES_KEYS,
    ENTRY_KEYS, TOTAL_KEYS, ACOES, DEST_PREFIXES, PROIBIDOS_REQ,
    EXEC_TOKENS, PASS, BLOCK)

SHA = re.compile(r"^[0-9a-f]{64}$")
IP = re.compile(r"\b\d{1,3}(?:\.\d{1,3}){3}\b")

def _strings(x):
    if isinstance(x, str): yield x
    elif isinstance(x, dict):
        for v in x.values(): yield from _strings(v)
    elif isinstance(x, list):
        for v in x: yield from _strings(v)

def _path_ok(p, prefix=None):
    return (isinstance(p, str) and p and not p.startswith(("/", "~"))
            and ".." not in p.split("/") and "\\" not in p and "//" not in p
            and not p.endswith("/") and (prefix is None or p.startswith(prefix)))

def check(plan):
    b = []
    if not isinstance(plan, dict): return [BLOCK, "plano-nao-objeto"]
    if set(plan) != TOP_KEYS: b.append("chaves-topo")
    if plan.get("schema") != SCHEMA: b.append("schema")
    if (plan.get("kernel"), plan.get("device"), plan.get("soc")) != (KERNEL, DEVICE, SOC):
        b.append("kernel-device-soc")
    for f in ("flashable", "authorizes", "executar", "parcial_autorizado"):
        if plan.get(f) is not False: b.append(f"flag-{f}")
    hw = plan.get("hw_evidence")
    if type(hw) is not int or hw != 0: b.append("hw_evidence")
    if plan.get("atomicidade") != "tudo_ou_nada": b.append("atomicidade")
    if plan.get("acoes_agora") != []: b.append("acoes_agora")
    pres = plan.get("preservation")
    if not isinstance(pres, dict) or set(pres) != PRES_KEYS:
        b.append("preservation-chaves")
    else:
        if pres.get("mode") != "preservado": b.append("preservation-mode")
        for f in ("delete", "move", "rename", "overwrite"):
            if pres.get(f) is not False: b.append(f"preservation-{f}")
    proib = plan.get("proibidos")
    if (not isinstance(proib, list) or len(proib) != len(set(map(str, proib)))
            or not PROIBIDOS_REQ <= set(proib if isinstance(proib, list) else [])):
        b.append("proibidos")
    for f in ("gate", "evidencia", "metodo"):
        if not isinstance(plan.get(f), str) or not plan[f].strip(): b.append(f)
    for s in _strings(plan):
        low = s.lower()
        if any(t in low for t in EXEC_TOKENS): b.append("token-execucao"); break
        if IP.search(s) or s.startswith("/home/"): b.append("abs-ou-ip"); break

    entries = plan.get("entries")
    if not isinstance(entries, list) or not entries:
        return [BLOCK] + sorted(set(b + ["entries-vazias"]))
    origens, destinos, ordens = [], [], []
    for i, e in enumerate(entries):
        tag = f"entry{i}"
        if not isinstance(e, dict) or set(e) != ENTRY_KEYS:
            b.append(f"{tag}-chaves"); continue
        origens.append(e["origem"]); destinos.append(e["destino"]); ordens.append(e["ordem"])
        if not _path_ok(e["origem"], "staging/"): b.append(f"{tag}-origem")
        if not _path_ok(e["destino"]) or not e["destino"].startswith(DEST_PREFIXES):
            b.append(f"{tag}-destino-fora-owns")
        for f in ("sha256_antes", "sha256_depois"):
            if not isinstance(e[f], str) or not SHA.match(e[f]): b.append(f"{tag}-{f}")
        # preservacao provada: conteudo identico antes/depois do plano
        if e["sha256_antes"] != e["sha256_depois"]: b.append(f"{tag}-preservacao-sha")
        if e["preservado"] is not True: b.append(f"{tag}-preservado")
        if e["acao"] not in ACOES: b.append(f"{tag}-acao")
        d = e["destino_sha256"]
        if d is not None and not (isinstance(d, str) and SHA.match(d)):
            b.append(f"{tag}-destino-sha")
        # no-clobber: copiar so p/ ausente; existente identico = skip; divergente bloqueia
        if e["acao"] == "copiar" and d is not None: b.append(f"{tag}-clobber-copiar")
        if e["acao"] == "skip_identico" and d != e["sha256_depois"]:
            b.append(f"{tag}-skip-divergente-ou-ausente")
        if type(e["ordem"]) is not int or e["ordem"] < 1: b.append(f"{tag}-ordem")
        if type(e["lote"]) is not int or e["lote"] < 1: b.append(f"{tag}-lote")
        if not isinstance(e["depende_de"], list) or len(e["depende_de"]) != len(set(map(str, e["depende_de"]))):
            b.append(f"{tag}-depende_de")
    if len(origens) != len(set(map(str, origens))): b.append("origem-duplicada")
    if len(destinos) != len(set(map(str, destinos))): b.append("destino-duplicado")
    # ordem contigua 1..N (sem buraco = sem entry perdida no meio)
    if sorted(o for o in ordens if type(o) is int) != list(range(1, len(entries) + 1)):
        b.append("ordem-nao-contigua")
    by_origem = {e["origem"]: e for e in entries if isinstance(e, dict) and "origem" in e}
    ordered = sorted([e for e in entries if isinstance(e, dict) and type(e.get("ordem")) is int],
                     key=lambda e: e["ordem"])
    # lotes atomicos: nao-decrescentes na ordem, comecam em 1, passo <=1
    lotes = [e["lote"] for e in ordered if type(e.get("lote")) is int]
    if lotes and (lotes[0] != 1 or any(y - x not in (0, 1) for x, y in zip(lotes, lotes[1:]))):
        b.append("lotes-nao-atomicos-contiguos")
    for e in ordered:
        for dep in e.get("depende_de") or []:
            if dep == e.get("origem"): b.append("dependencia-self")
            elif dep not in by_origem: b.append("dependencia-desconhecida")
            elif not (type(by_origem[dep].get("ordem")) is int
                      and by_origem[dep]["ordem"] < e["ordem"]):
                b.append("dependencia-fora-de-ordem")  # ciclo/atraso topologico
    totals = plan.get("totals")
    if not isinstance(totals, dict) or set(totals) != TOTAL_KEYS:
        b.append("totals-chaves")
    else:
        exp = {"entries": len(entries),
               "copiar": sum(e.get("acao") == "copiar" for e in entries if isinstance(e, dict)),
               "skip_identico": sum(e.get("acao") == "skip_identico" for e in entries if isinstance(e, dict)),
               "preservados": sum(e.get("preservado") is True for e in entries if isinstance(e, dict)),
               "lotes": len(set(lotes))}
        if totals != exp: b.append("totals-divergentes")
        if exp["preservados"] != len(entries): b.append("nem-todos-preservados")
    return [PASS] if not b else [BLOCK] + sorted(set(b))

def main(argv):
    if len(argv) != 2:
        print(BLOCK, "uso: import13_checker.py plano.json"); return 2
    try:
        plan = json.loads(Path(argv[1]).read_text(encoding="utf-8"))
    except Exception as exc:
        print(BLOCK, f"leitura:{exc.__class__.__name__}"); return 2
    verdict = check(plan)
    print(" ".join(verdict))
    return 0 if verdict == [PASS] else 1

if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
