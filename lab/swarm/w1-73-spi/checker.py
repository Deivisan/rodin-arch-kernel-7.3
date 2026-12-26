#!/usr/bin/env python3
"""Checker fail-closed w1-73-spi: desenho offline SPI mt6899/rodin 7.3.

NAO-FLASHABLE, HW=0. Valida somente a matriz JSON (inventario/gates);
nao abre SPI/chrdev/TEE, nao executa comando, nao autoriza flip/ensaio.
Qualquer desvio, campo extra/ausente, tipo frouxo ou duplicata = FAIL.
Fatos herdados da auditoria w4-73-spi (patch stage16 0088 + DT vendor
historica); nao sao prova de hardware no 7.3.
"""
import json, sys
from pathlib import Path

TOP = {"lane","nao_flashable","hw","authorizes","flip","ensaio",
       "controllers","clients","spi3_conflict","blockers","gates"}
CTRL = {
 "spi1": {"name":"spi1","reg":"0x11011800","irq":753,"role":"touch",
          "compatible":"mediatek,mt6899-spi","status":"disabled"},
 "spi3": {"name":"spi3","reg":"0x11013800","irq":755,"role":"contested",
          "compatible":"mediatek,mt6899-spi","status":"disabled"},
}
CLIENTS = {
 "touch": {"name":"touch","controller":"spi1","cs":0,"irq_gpio":9,
           "reset_gpio":134,"status":"disabled","in_ensaio":False,
           "selected":None,"excluded_from_ensaio":False},
 "fingerprint": {"name":"fingerprint","controller":None,"cs":None,
           "irq_gpio":8,"reset_gpio":60,"status":"disabled",
           "in_ensaio":False,"selected":None,"excluded_from_ensaio":True},
 "ese": {"name":"ese","controller":"spi3","cs":0,"irq_gpio":None,
           "reset_gpio":None,"status":"disabled","in_ensaio":False,
           "selected":None,"excluded_from_ensaio":True},
}
BLOCKERS = ["clocks","ese_nfcc_dependency","fingerprint_tee","pericfg_0x11036000",
 "pinctrl","reset_bit_vendor","spi3_owner","spi_mt65xx_compat_data",
 "touch_thp_daemon"]
GATES = ["G0","G1","G2","G3"]

def _exact(obj, want, label, e):
    if not isinstance(obj, dict):
        e.append(f"{label}: nao-objeto"); return False
    if set(obj) != set(want):
        e.append(f"{label}: chaves {sorted(obj)} != {sorted(want)}"); return False
    for k, v in want.items():
        # tipo estrito: bool nao passa por int e vice-versa
        if type(obj[k]) is not type(v) or obj[k] != v:
            e.append(f"{label}.{k}={obj[k]!r} != {v!r}")
    return True

def check(d):
    e = []
    if not isinstance(d, dict):
        return ["topo: nao-objeto"]
    if set(d) != TOP:
        e.append(f"topo: chaves {sorted(d)} != {sorted(TOP)}")
    if d.get("lane") != "w1-73-spi": e.append("lane")
    if d.get("nao_flashable") is not True: e.append("nao_flashable!=true")
    if type(d.get("hw")) is not int or d.get("hw") != 0: e.append("hw!=0")
    for k in ("authorizes","flip","ensaio"):
        if d.get(k) is not False: e.append(f"{k}!=false")
    for label, want_map in (("controllers",CTRL),("clients",CLIENTS)):
        items = d.get(label)
        if not isinstance(items, list) or len(items) != len(want_map):
            e.append(f"{label}: tamanho != {len(want_map)}"); continue
        names = [i.get("name") if isinstance(i,dict) else None for i in items]
        if len(set(names)) != len(names): e.append(f"{label}: duplicata")
        if set(names) != set(want_map): e.append(f"{label}: nomes {names}")
        for i in items:
            if isinstance(i,dict) and i.get("name") in want_map:
                _exact(i, want_map[i["name"]], f"{label}.{i['name']}", e)
    _exact(d.get("spi3_conflict"),
           {"unresolved":True,"owner":None,"claimants":["ese","fingerprint"]},
           "spi3_conflict", e)
    if d.get("blockers") != BLOCKERS: e.append("blockers != lista exata ordenada")
    gates = d.get("gates")
    if not isinstance(gates,list) or [g.get("id") if isinstance(g,dict) else None
                                    for g in gates] != GATES:
        e.append("gates != G0..G3 em ordem")
    else:
        for g in gates:
            _exact(g, {"id":g["id"],"executed":False,"authorizes":False},
                   f"gates.{g['id']}", e)
    blob = json.dumps(d, sort_keys=True)
    if '"okay"' in blob: e.append("okay proibido em qualquer campo")
    return e

def main(argv):
    base = Path(__file__).parent
    paths = argv[1:] or [str(base/"matriz.json")]
    rc = 0
    for p in paths:
        try:
            errs = check(json.loads(Path(p).read_text()))
        except Exception as exc:  # fail-closed: ilegivel/invalido = FAIL
            errs = [f"leitura/JSON: {exc}"]
        print(("PASS " if not errs else "FAIL ") + p +
              ("" if not errs else ": " + "; ".join(errs)))
        rc |= bool(errs)
    return rc

if __name__ == "__main__":
    sys.exit(main(sys.argv))
