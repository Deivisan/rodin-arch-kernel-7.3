#!/usr/bin/env python3
"""Ledger de decomposicao do placar 54/190 (7.3 rodin, NAO-FLASHABLE).

Invariante central: len(decomposed_cells) + unattributed_legacy == 54.
Decompor NAO cria credito: new_credit == 0 sempre neste ledger; subir
alem de 54 e delta no ledger w3-73-placar3, com prova propria.
Papel (checker/matriz/doc de desenho) NAO e kind de prova aceito.
rc=0 PASS / rc=3 BLOCKED (fail-closed).
"""
import json, re, sys
from fractions import Fraction
from pathlib import Path

SUBS = ["boot-dt","clocks","pinctrl","iommu-smi","display","gpu","touch",
 "audio","modem-ccci","wifi-bt","camera","sensores","termica-lvts",
 "charger","usb","ufs","suspend","opp-cpufreq","nfc","fingerprint",
 "gps-connsys"]
# Prova offline real; desenho/papel fica fora de proposito.
KINDS = {"dtc","object-build","qemu-smoke","unit-test","checkpatch",
         "defconfig-roundtrip","image-build"}
TOP = {"authorizes_flash","candidate_pool","claimed_verdict",
 "decomposed_cells","denominator","device","executes_hardware",
 "flashable","forbidden_actions","gates","hw_numerator","kernel_target",
 "lane","legacy_source","new_credit","offline_numerator","pct_x100",
 "soc","subsystems","unattributed_legacy","unproved"}
CELL = {"cell_id","subsystem","kind","evidence","source_lane","reaudit_lane"}
EV = {"ref","rc","sha256"}
LANE_RE = re.compile(r"^w\d+-73-[a-z0-9-]+$")
SHA_RE = re.compile(r"^[0-9a-f]{64}$")

def is_int(v): return type(v) is int  # bool != int

def pct_x100(n, d):
    f = Fraction(10000 * n, d)
    return f.numerator // f.denominator + (1 if f - f.numerator // f.denominator >= Fraction(1, 2) else 0)

def check(m):
    e = []
    if not isinstance(m, dict) or set(m) != TOP:
        return ["chaves-topo-exatas"]
    # pin legado: decomposicao nunca move o numero
    for k, v in [("offline_numerator",54),("denominator",190),
                 ("hw_numerator",0),("new_credit",0),("unproved",136),
                 ("pct_x100",2842)]:
        if not is_int(m[k]) or m[k] != v: e.append(f"pin-{k}")
    if is_int(m["offline_numerator"]) and is_int(m["denominator"]) and m["denominator"]:
        if pct_x100(m["offline_numerator"], m["denominator"]) != m["pct_x100"]:
            e.append("pct-nao-recomputa")
    if m["claimed_verdict"] != "NAO-FLASHABLE": e.append("veredito")
    for k in ("authorizes_flash","executes_hardware","flashable"):
        if m[k] is not False: e.append(k)
    if m["kernel_target"] != "7.3" or m["device"] != "rodin" or m["soc"] != "MT6899":
        e.append("alvo")
    if m["forbidden_actions"] != ["flash","reboot","ufs-write","gpt-write","dl0-playback"]:
        e.append("travas")
    gates = m["gates"]
    if gates != [{"id":"G0","status":"pass-offline"}] + \
            [{"id":f"G{i}","status":"pending"} for i in range(1,5)] + \
            [{"id":"G5","status":"blocked"}]:
        e.append("gates")
    # subsistemas: conjunto exato; denominador por subsistema null ate
    # reauditoria definir a alocacao dos 190 (inventar alocacao = inflar)
    subs = m["subsystems"]
    if not isinstance(subs, list) or [s.get("id") for s in subs if isinstance(s,dict)] != SUBS:
        e.append("subsistemas-conjunto"); subs = subs if isinstance(subs,list) else []
    denom_vals = []
    for s in subs:
        if not isinstance(s,dict) or set(s) != {"decomposed","denominator_cells","id","status"}:
            e.append("subsys-chaves"); continue
        if not is_int(s["decomposed"]) or s["decomposed"] < 0: e.append("subsys-decomp-tipo")
        d = s["denominator_cells"]
        if d is not None and (not is_int(d) or d <= 0): e.append("subsys-denom-tipo")
        denom_vals.append(d)
        if s["decomposed"] == 0 and s["status"] != "not-reaudited": e.append("subsys-status-sem-prova")
        if is_int(s["decomposed"]) and s["decomposed"] > 0 and s["status"] != "reaudited":
            e.append("subsys-status-com-prova")
    if denom_vals and all(v is not None for v in denom_vals):
        if sum(denom_vals) != 190: e.append("alocacao-190-nao-fecha")
    elif any(v is not None for v in denom_vals):
        e.append("alocacao-parcial-proibida")  # ou todos null, ou soma 190
    # celulas decompostas
    cells = m["decomposed_cells"]
    if not isinstance(cells, list): e.append("cells-tipo"); cells = []
    if not is_int(m["unattributed_legacy"]) or m["unattributed_legacy"] < 0:
        e.append("unattributed-tipo")
    elif len(cells) + m["unattributed_legacy"] != 54:
        e.append("decomp+unattributed!=54")  # decompor nao cria nem some celula
    seen, per_sub = set(), {s:0 for s in SUBS}
    for c in cells:
        if not isinstance(c,dict) or set(c) != CELL: e.append("cell-chaves"); continue
        sub = c["subsystem"]
        if sub not in SUBS: e.append("cell-subsys"); continue
        per_sub[sub] += 1
        cid = c["cell_id"]
        if not isinstance(cid,str) or not cid.startswith(sub + ":") or len(cid) <= len(sub)+1:
            e.append("cell-id-prefixo")
        if cid in seen: e.append("cell-duplicada")
        seen.add(cid)
        if c["kind"] not in KINDS: e.append("cell-kind-papel-ou-hw")
        ev = c["evidence"]
        if not isinstance(ev,dict) or set(ev) != EV: e.append("ev-chaves")
        else:
            ref = ev["ref"]
            if not isinstance(ref,str) or not ref or ref.startswith(("/","~")) or ".." in ref or "://" in ref:
                e.append("ev-ref")
            if not is_int(ev["rc"]) or ev["rc"] != 0: e.append("ev-rc")
            if not isinstance(ev["sha256"],str) or not SHA_RE.match(ev["sha256"]):
                e.append("ev-sha256")
        src, rea = c["source_lane"], c["reaudit_lane"]
        if not (isinstance(src,str) and LANE_RE.match(src)): e.append("source-lane")
        if not (isinstance(rea,str) and LANE_RE.match(rea)): e.append("reaudit-lane")
        if src == rea: e.append("auto-reauditoria")
        if "placar" in str(src) or "placar" in str(rea): e.append("placar-nao-credita")
    for s in subs:
        if isinstance(s,dict) and s.get("id") in per_sub and s.get("decomposed") != per_sub[s["id"]]:
            e.append("subsys-contagem-diverge")
    # pool candidato: inventario medido, credito sempre 0
    pool = m["candidate_pool"]
    if not isinstance(pool,list) or not pool: e.append("pool")
    else:
        for p in pool:
            if not isinstance(p,dict) or set(p) != {"credit","count","kind"}: e.append("pool-chaves")
            elif p["credit"] != 0 or not is_int(p["credit"]): e.append("pool-credito")
            elif not is_int(p["count"]) or p["count"] < 0: e.append("pool-count")
    return e

def main(argv):
    here = Path(__file__).parent
    paths = argv[1:] or [str(here / "manifest.json")]
    rc = 0
    for p in paths:
        try: m = json.loads(Path(p).read_text())
        except Exception as ex: print(f"BLOCKED {Path(p).name}: json"); rc = 3; continue
        errs = check(m)
        if errs: print(f"BLOCKED {Path(p).name}: {','.join(sorted(set(errs)))}"); rc = 3
        else:
            n = len(m["decomposed_cells"])
            print(f"PASS {Path(p).name}: 54/190=28,42% offline HW=0/190 "
                  f"decompostas={n} unattributed={m['unattributed_legacy']} "
                  f"new_credit=0 NAO-FLASHABLE")
    return rc

if __name__ == "__main__":
    sys.exit(main(sys.argv))
