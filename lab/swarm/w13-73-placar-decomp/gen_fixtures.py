#!/usr/bin/env python3
"""Fixtures sinteticas: provam a aritmetica/regra, NAO sao prova real."""
import copy, json
from pathlib import Path
HERE = Path(__file__).parent
base = json.loads((HERE/"manifest.json").read_text())
SHA = "a"*64
def cell(sub="boot-dt", cid=None, kind="dtc", src="w9-73-dt9", rea="w10-73-dt10", **ev):
    e = {"ref":"docs/real/73-qemu-smoke-local.md","rc":0,"sha256":SHA}; e.update(ev)
    return {"cell_id":cid or f"{sub}:uart0-okay","subsystem":sub,"kind":kind,
            "evidence":e,"source_lane":src,"reaudit_lane":rea}
def decomp(m, cells):
    m["decomposed_cells"]=cells; m["unattributed_legacy"]=54-len(cells)
    for s in m["subsystems"]:
        s["decomposed"]=sum(1 for c in cells if c["subsystem"]==s["id"])
        if s["decomposed"]: s["status"]="reaudited"
    return m
F = {}
F["pass-manifest"] = copy.deepcopy(base)
F["pass-decomp-1-sintetica"] = decomp(copy.deepcopy(base), [cell()])
F["pass-decomp-2-subsys"] = decomp(copy.deepcopy(base),
    [cell(), cell("clocks","clocks:topckgen-objeto","object-build","w9-73-clk9","w10-73-clk10")])
def mut(name, fn, src=None):
    m = copy.deepcopy(src or base); fn(m); F[name]=m
mut("fail-infla-55", lambda m: m.update(offline_numerator=55, unattributed_legacy=55))
mut("fail-decomp-cria-credito", lambda m: m.update(new_credit=1),
    decomp(copy.deepcopy(base),[cell()]))
mut("fail-soma-nao-fecha", lambda m: m.update(unattributed_legacy=52),
    decomp(copy.deepcopy(base),[cell()]))
mut("fail-celula-duplicada", lambda m: None,
    decomp(copy.deepcopy(base),[cell(),cell()]))
mut("fail-kind-papel", lambda m: None,
    decomp(copy.deepcopy(base),[cell(kind="checker-desenho")]))
mut("fail-kind-hw", lambda m: None,
    decomp(copy.deepcopy(base),[cell(kind="hw-boot")]))
mut("fail-auto-reauditoria", lambda m: None,
    decomp(copy.deepcopy(base),[cell(rea="w9-73-dt9")]))
mut("fail-placar-credita", lambda m: None,
    decomp(copy.deepcopy(base),[cell(src="w1-73-placar")]))
mut("fail-ev-rc", lambda m: None, decomp(copy.deepcopy(base),[cell(rc=1)]))
mut("fail-ev-sha-curto", lambda m: None, decomp(copy.deepcopy(base),[cell(sha256="abc")]))
mut("fail-ev-ref-absoluta", lambda m: None, decomp(copy.deepcopy(base),[cell(ref="/etc/passwd")]))
mut("fail-cell-outro-subsys", lambda m: None,
    decomp(copy.deepcopy(base),[cell(cid="clocks:uart0-okay")]))
mut("fail-alocacao-parcial", lambda m: m["subsystems"][0].update(denominator_cells=10))
mut("fail-alocacao-nao-190", lambda m: [s.update(denominator_cells=9) for s in m["subsystems"]])
mut("fail-hw-inventado", lambda m: m.update(hw_numerator=1))
mut("fail-pct-2843", lambda m: m.update(pct_x100=2843))
mut("fail-bool-int", lambda m: m.update(unattributed_legacy=True))
mut("fail-string-num", lambda m: m.update(offline_numerator="54"))
mut("fail-pool-credito", lambda m: m["candidate_pool"][0].update(credit=1))
mut("fail-g5-pass", lambda m: m["gates"][5].update(status="pass"))
mut("fail-authorizes", lambda m: m.update(authorizes_flash=True))
mut("fail-contagem-subsys", lambda m: m["subsystems"][0].update(decomposed=1,status="reaudited"))
mut("fail-chave-desconhecida", lambda m: m.update(extra=1))
mut("fail-denominador-95", lambda m: m.update(denominator=95))
for name, m in F.items():
    (HERE/"fixtures"/f"{name}.json").write_text(json.dumps(m,indent=1,sort_keys=True)+"\n")
print(f"{len(F)} fixtures: {sum(n.startswith('pass') for n in F)} pass + "
      f"{sum(n.startswith('fail') for n in F)} fail")
