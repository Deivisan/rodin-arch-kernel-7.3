#!/usr/bin/env python3
"""Fail-closed checker + mutation proof. Sem build, sem PC, HW0.
Valida 10 schemas display/camera (13 compatibles, incl. disp-pipeline
e rodin-camera lane54) e prova que mutacoes
(status okay/ausente, prop desconhecida, compatible trocado,
reg extra) sao rejeitadas pelo contrato disabled-only."""
import copy, pathlib, sys
import yaml
BASE = pathlib.Path(__file__).resolve().parents[2] / "Documentation/devicetree/bindings"
CLUSTER_UNCOVERED = {
 "mediatek,mt6899-dsi","mediatek,mt6899-mipi-tx",
 "o10_42_02_0a_dsc_vdo,lcm","o10_36_02_0b_dsc_vdo,lcm",
 "xiaomi,touch-spi","mediatek,seninf-core","mediatek,seninf-csi",
 "mediatek,mt6899-camisp","mediatek,cam-raw",
 "mediatek,mt6899-disp-mutex","mediatek,mt6899-disp-ovl",
 "mediatek,mt6899-disp-dsc","mediatek,mt6899-rodin-camera"}
ALREADY_COVERED = {"mediatek,mt6899-mali","arm,mali-valhall-csf",
 "xiaomi,rodin-o10-42-02-0a",
 "xiaomi,rodin-o10-36-02-0b","focaltech,ft3683g"}

def compatibles_of(schema):
    # Forma do meta-schema: compatible items: [- const/- enum];
    # const/enum solto com maxItems mistura escalar/array.
    c = schema["properties"]["compatible"]
    if "const" in c: return {c["const"]}
    if "enum" in c: return set(c["enum"])
    vals=set()
    for item in c.get("items",[]):
        if "const" in item: vals.add(item["const"])
        vals.update(item.get("enum",[]))
    return vals

def validate(schema, node):
    errs=[]
    props=schema["properties"]
    for r in schema.get("required",[]):
        if r not in node: errs.append(f"missing {r}")
    if schema.get("unevaluatedProperties") is False:
        for k in node:
            if k not in props: errs.append(f"unknown {k}")
    for k,v in node.items():
        spec=props.get(k)
        if not isinstance(spec,dict): continue
        if "const" in spec and v!=spec["const"]: errs.append(f"{k} != const {spec['const']!r}")
        if "enum" in spec and v not in spec["enum"]: errs.append(f"{k} not in enum")
        if k=="compatible" and isinstance(spec.get("items"),list):
            allowed=set()
            for item in spec["items"]:
                if "const" in item: allowed.add(item["const"])
                allowed.update(item.get("enum",[]))
            if v not in allowed: errs.append(f"compatible {v!r} fora de {sorted(allowed)}")
        if isinstance(v,list):
            if "maxItems" in spec and len(v)>spec["maxItems"]: errs.append(f"{k} > maxItems")
            if "minItems" in spec and len(v)<spec["minItems"]: errs.append(f"{k} < minItems")
    return errs

def main():
    files=[BASE/r for r in (
     "display/mediatek,mt6899-dsi.yaml","phy/mediatek,mt6899-mipi-tx.yaml",
     "display/panel/xiaomi,rodin-o10-lcm.yaml",
     "input/touchscreen/xiaomi,touch-spi.yaml",
     # camera: dono ondas34 (dedupe fase B, sem schema duplicado)
     "media/mediatek,seninf-core.yaml","media/mediatek,seninf-csi.yaml",
     "media/mediatek,mt6899-camisp.yaml","media/mediatek,cam-raw.yaml",
     # lane54: forma forte ja na main, faltava prova/mutante aqui
     "display/mediatek,mt6899-disp-pipeline.yaml",
     "media/mediatek,mt6899-rodin-camera.yaml")]
    assert len(files)==10, files
    covered=set(); fails=[]
    for f in files:
        s=yaml.safe_load(f.read_text())
        st=s["properties"]["status"]
        assert st.get("const")=="disabled" or st.get("enum")==["disabled"], f
        assert s["unevaluatedProperties"] is False, f
        assert "additionalProperties" not in s, f
        assert "status" in s["required"], f
        assert all('status = "disabled"' in e for e in s["examples"]), f
        assert "okay" not in str(s["properties"]["status"]), f
        covered|=compatibles_of(s)
        # node valido minimo
        node={}
        for r in s["required"]:
            spec=s["properties"][r]
            if not isinstance(spec,dict): spec={}
            node[r]=(sorted(compatibles_of(s))[0] if r=="compatible" else spec.get("const", (spec.get("enum") or ["x"])[0] if "enum" in spec else [1]*spec.get("minItems",1)))
            if r=="reg" and not isinstance(node[r],list): node[r]=[node[r]] if isinstance(spec,dict) and "maxItems" in spec else node[r]
        # reg const 0 (touch) fica escalar; demais lista
        base_errs=validate(s,node)
        muts={}
        m=copy.deepcopy(node); m["status"]="okay"; muts["status-okay"]=m
        m=copy.deepcopy(node); del m["status"]; muts["status-ausente"]=m
        m=copy.deepcopy(node); m["propriedade-inventada"]=1; muts["prop-desconhecida"]=m
        m=copy.deepcopy(node); m["compatible"]="inventado,foo"; muts["compatible-trocado"]=m
        spec=s["properties"].get("reg",{})
        if isinstance(spec,dict) and "maxItems" in spec:
            m=copy.deepcopy(node); m["reg"]=[0]*(spec["maxItems"]+1); muts["reg-extra"]=m
        results={k:bool(validate(s,v)) for k,v in muts.items()}
        ok = not base_errs and all(results.values())
        print(f"{'PASS' if ok else 'FAIL'} {f.name}: base_errs={base_errs} mutacoes_rejeitadas={results}")
        if not ok: fails.append(f.name)
    print(f"cobertura: {len(covered)}/13 {sorted(covered)}")
    print(f"ja-cobertos-nao-duplicados: {sorted(ALREADY_COVERED)}")
    assert covered==CLUSTER_UNCOVERED, covered ^ CLUSTER_UNCOVERED
    assert not (covered & ALREADY_COVERED)
    if fails: print("FAIL",fails); return 1
    print("PASS 10 schemas display/camera, 13/13 compatibles, todas mutacoes rejeitadas, HW0")
    return 0
if __name__=="__main__": sys.exit(main())
