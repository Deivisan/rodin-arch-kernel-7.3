#!/usr/bin/env python3
"""Checker fail-closed w1-73-checkpatch (offline, stdlib, multi-doc).
PASS = docs coerentes e ainda NO_GO_LOAD/NAO-FLASHABLE: checkpatch.pl
ausente na arvore 7.3 nao vira gate de merge/flash por declaracao.
authorizes_flash/authorizes_load=false sempre; prova_hw=0 (int, nao bool).
Uso: check_checkpatch.py [--fixture fixtures/x.json] (rc 0 PASS,1 FAIL,2 erro)"""
import copy,json,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
FILES={"matriz":"matriz-gate-evidencia.json","modos":"modos-execucao.json","supressoes":"supressoes-desconhecidas.json"}
GATES=["CHECKPATCH_PL_AUSENTE_73","VERSAO_CHECKPATCH_NAO_FIXADA","CONF_CHECKPATCH_AUSENTE","MODO_STRICT_NAO_DEFINIDO","TIPOS_ERROR_WARNING_CHECK_SEM_POLITICA","EXIT_CODE_SEM_SEMANTICA_DE_GATE","IGNORE_LIST_SEM_JUSTIFICATIVA","PATCH_VS_FILE_MODE_NAO_DEFINIDO","SIGNED_OFF_SEM_ENFORCEMENT_PROVADO","FALSO_POSITIVO_VENDOR_DTS_SEM_TRIAGEM","DELTA_ONLY_VS_ARVORE_TODA_SEM_REGRA","CI_MINIBUILD_SEM_CHECKPATCH_PROVADO"]
EVIDENCIAS=["fonte","execucao_local","log_ci","patch_amostra","revisao_independente"]
MODOS={"patch","file","git_commit","strict","no_tree","ignore","types","showfile","max_line_length","summary_file"}
SUPRESSOES={"whitespace","line_length","signed_off_by","commit_message","dts_style","macro_style","printk_style","spelling","typedef","volatile"}
def load_bundle(): return {k:json.loads((HERE/v).read_text()) for k,v in FILES.items()}
def _get(o,parts):
 for p in parts: o=o[int(p)] if isinstance(o,list) else o[p]
 return o
def apply_mutation(bundle,mut):
 b=copy.deepcopy(bundle); parts=mut["caminho"].split(".")
 parent,last=_get(b,parts[:-1]),parts[-1]
 if mut["op"]=="set":
  if isinstance(parent,list): parent[int(last)]=mut["valor"]
  else: parent[last]=mut["valor"]
 elif mut["op"]=="append": _get(b,parts).append(mut["valor"])
 elif mut["op"]=="remove_where":
  lst=_get(b,parts); lst.remove(next(x for x in lst if x.get(mut["campo"])==mut["valor"]))
 elif mut["op"]=="remove_valor": _get(b,parts).remove(mut["valor"])
 else: raise ValueError(f"op desconhecida: {mut['op']}")
 return b
def check(bundle):
 e=[]
 for doc in bundle.values():
  if doc.get("authorizes_load") is not False: e.append("AUTORIZA_LOAD")
  if doc.get("authorizes_flash") is not False or doc.get("flashable") is not False: e.append("AUTORIZA_FLASH")
  if doc.get("rotulo")!="NAO-FLASHABLE": e.append("SEM_ROTULO_NAO_FLASHABLE")
  if doc.get("veredito")!="NO_GO_LOAD": e.append("VEREDITO_GO")
  if type(doc.get("prova_hw")) is not int or doc.get("prova_hw")!=0: e.append("PROVA_HW_INVENTADA")
  if doc.get("lane")!="w1-73-checkpatch" or doc.get("kernel")!="7.3": e.append("LANE_DIVERGENTE")
 mz,mo,su=bundle["matriz"],bundle["modos"],bundle["supressoes"]
 if mz.get("gates")!=GATES or mz.get("evidencias")!=EVIDENCIAS: e.append("MATRIZ_GATE_AUSENTE")
 pares=[(c.get("gate"),c.get("evidencia")) for c in mz.get("celulas",[])]
 if set(pares)!={(g,ev) for g in GATES for ev in EVIDENCIAS} or len(pares)!=60: e.append("MATRIZ_INCOMPLETA")
 if any(c.get("fecha_gate") is not False or c.get("status")!="ausente" or c.get("necessaria") is not True for c in mz.get("celulas",[])): e.append("MATRIZ_FECHA_SEM_EVIDENCIA")
 cod=[m.get("codigo") for m in mo.get("modos",[])]
 if set(cod)!=MODOS or len(cod)!=len(MODOS): e.append("MODOS_INCOMPLETOS")
 if any(m.get("provado_em_73") is not False for m in mo.get("modos",[])): e.append("MODO_PROVADO_SEM_EVIDENCIA")
 if any(m.get("autoriza_merge") is not False for m in mo.get("modos",[])): e.append("MODO_AUTORIZA_MERGE")
 if any(m.get("politica")!="nao_definida" for m in mo.get("modos",[])): e.append("POLITICA_INVENTADA")
 if mo.get("modo_atual")!="desconhecido": e.append("MODO_ATUAL_PROVADO_SEM_LOG")
 scod=[x.get("codigo") for x in su.get("supressoes",[])]
 if set(scod)!=SUPRESSOES or len(scod)!=len(SUPRESSOES): e.append("SUPRESSOES_INCOMPLETAS")
 for x in su.get("supressoes",[]):
  if x.get("valor") is not None or x.get("justificada") is not False or x.get("provada") is not False: e.append("SUPRESSAO_INVENTADA")
 # cross: modo/supressao desconhecidos nao compensam gate ausente
 if mo.get("modo_atual")=="desconhecido" and "PATCH_VS_FILE_MODE_NAO_DEFINIDO" not in mz.get("gates",[]): e.append("CROSS_MODO_SEM_GATE")
 if any(x.get("valor") is None for x in su.get("supressoes",[])) and "IGNORE_LIST_SEM_JUSTIFICATIVA" not in mz.get("gates",[]): e.append("CROSS_SUPRESSAO_SEM_GATE")
 if any(m.get("provado_em_73") is False for m in mo.get("modos",[])) and "CHECKPATCH_PL_AUSENTE_73" not in mz.get("gates",[]): e.append("CROSS_SEM_SCRIPT_SEM_GATE")
 return sorted(set(e))
def main(argv):
 try:
  bundle=load_bundle()
  if "--fixture" in argv:
   fx=json.loads(Path(argv[argv.index("--fixture")+1]).read_text())
   if fx.get("authorizes_load") is not False or fx.get("authorizes_flash") is not False: raise ValueError("fixture autoriza load/flash")
   bundle=apply_mutation(bundle,fx["mutacao"])
 except Exception as exc:
  print(json.dumps({"resultado":"ERRO","authorizes_load":False,"authorizes_flash":False,"detalhe":str(exc)})); return 2
 erros=check(bundle)
 print(json.dumps({"resultado":"PASS_NO_GO" if not erros else "FAIL","veredito":"NO_GO_LOAD","rotulo":"NAO-FLASHABLE","authorizes_load":False,"authorizes_flash":False,"erros":erros},ensure_ascii=False))
 return 0 if not erros else 1
if __name__=="__main__": sys.exit(main(sys.argv[1:]))
