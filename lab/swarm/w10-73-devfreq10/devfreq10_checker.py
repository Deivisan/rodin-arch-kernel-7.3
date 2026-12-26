#!/usr/bin/env python3
"""Checker fail-closed devfreq10. Uso: [--fixture PATH] (default spec.json)."""
import json,sys,re,pathlib
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from devfreq10_modelo import DOMINIOS,EVIDENCIAS,GOVERNORS_GENERICOS,GATES,PROIBIDOS,matriz_esperada
TOP={"lane","kernel","soc","status","hw_validado_pct","authorizes","flashable","executar","enable_liberado","placar","acoes_agora","proibidos","dominios","governors","gates","matriz","evidencia","notas"}
DOMK={"id","papel","compatible","driver","node_status","governor_selecionado","frequencias_hz","frequencia_min_hz","frequencia_max_hz","opp_tabela","tensao_uv","polling_ms","upthreshold_pct","downdifferential_pct","provado_rodin_73","enable_liberado"}
NULLS=("compatible","driver","governor_selecionado","frequencias_hz","frequencia_min_hz","frequencia_max_hz","opp_tabela","tensao_uv","polling_ms","upthreshold_pct","downdifferential_pct")
PAPEIS={"ddr-emi":"memoria-ddr","gpu-mali":"gpu"}
def fail(m): raise ValueError(m)
def exact_bool(v,exp,name):
    if type(v) is not bool or v is not exp: fail(name)
def exact_int(v,exp,name):
    if type(v) is not int or v!=exp: fail(name)
def scan(obj):
    if isinstance(obj,str):
        low=obj.lower()
        if re.search(r"100\.[0-9]+\.[0-9]+\.[0-9]+",obj) or "/ho"+"me/" in obj or "tok"+"en" in low or "pass"+"word" in low or "sec"+"ret" in low or ".py"+"c" in low: fail("contrabando em string")
    elif isinstance(obj,dict):
        for v in obj.values(): scan(v)
    elif isinstance(obj,list):
        for v in obj: scan(v)
def check(s):
    if not isinstance(s,dict) or set(s)!=TOP: fail("chaves topo")
    scan(s)
    if s["lane"]!="w10-73-devfreq10" or s["kernel"]!="7.3" or s["soc"]!="MT6899" or s["status"]!="NAO-FLASHABLE": fail("identidade")
    exact_int(s["hw_validado_pct"],0,"hw")
    for k in ("authorizes","flashable","executar","enable_liberado"): exact_bool(s[k],False,k)
    if not isinstance(s["placar"],dict) or set(s["placar"])!={"atual","total"}: fail("placar chaves")
    exact_int(s["placar"]["atual"],54,"placar atual"); exact_int(s["placar"]["total"],190,"placar total")
    if s["acoes_agora"]!=[]: fail("acoes")
    if s["proibidos"]!=list(PROIBIDOS): fail("proibidos")
    doms=s["dominios"]
    if not isinstance(doms,list) or [d.get("id") if isinstance(d,dict) else None for d in doms]!=list(DOMINIOS): fail("dominios ordem/conjunto")
    for d in doms:
        if set(d)!=DOMK: fail("dominio chaves")
        if d["papel"]!=PAPEIS[d["id"]] or d["node_status"]!="desenho-disabled": fail("dominio papel/status")
        for k in NULLS:
            if d[k] is not None: fail("null obrigatorio "+k)
        exact_bool(d["provado_rodin_73"],False,"provado"); exact_bool(d["enable_liberado"],False,"enable dominio")
    g=s["governors"]
    if not isinstance(g,dict) or set(g)!={"conhecidos_genericos","selecionado","provado_rodin"}: fail("governors chaves")
    if g["conhecidos_genericos"]!=list(GOVERNORS_GENERICOS) or g["selecionado"] is not None: fail("governor selecionado/conhecidos")
    exact_bool(g["provado_rodin"],False,"governor provado")
    gates=s["gates"]
    if not isinstance(gates,list) or [x.get("id") if isinstance(x,dict) else None for x in gates]!=list(GATES): fail("gates ordem")
    for x in gates:
        if set(x)!={"id","provado","evidencia"} or x["evidencia"] is not None: fail("gate chaves/evidencia")
        exact_bool(x["provado"],False,"gate provado")
    if s["matriz"]!=matriz_esperada(): fail("matriz")
    ev=s["evidencia"]
    if not isinstance(ev,dict) or set(ev)!={"proveniencia","sha256","rc","amostras"}: fail("evidencia chaves")
    if ev["proveniencia"] is not None or ev["sha256"] is not None or ev["rc"] is not None or ev["amostras"]!=[]: fail("evidencia deve ser vazia/null")
    if not isinstance(s["notas"],str) or len(s["notas"])<20: fail("notas")
    return True
def main(argv):
    p=pathlib.Path(__file__).resolve().parent/"spec.json"
    if argv:
        if len(argv)!=2 or argv[0]!="--fixture": print("uso: [--fixture PATH]",file=sys.stderr); return 2
        p=pathlib.Path(argv[1])
    try:
        data=json.loads(p.read_text())
        if not data: fail("vazio")
        check(data)
    except Exception as e:
        print(f"FAIL {p.name}: {e}",file=sys.stderr); return 1
    print(f"PASS {p.name} NAO-FLASHABLE HW=0 authorizes=false placar=54/190")
    return 0
if __name__=="__main__": raise SystemExit(main(sys.argv[1:]))
