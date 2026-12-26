#!/usr/bin/env python3
"""Checker fail-closed w1-73-charger (offline, stdlib, multi-doc).
PASS = docs coerentes e ainda NO_GO_LOAD/NAO-FLASHABLE.
authorizes_flash/authorizes_load=false sempre; prova_hw=0.
Uso: check_charger.py [--fixture fixtures/x.json] (rc 0 PASS,1 FAIL,2 erro)"""
import copy,json,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
FILES={"matriz":"matriz-gate-evidencia.json","estados":"estados-carga.json","limites":"limites-desconhecidos.json"}
GATES=["CHARGER_IC_DESCONHECIDO_73","DT_CHARGER_AUSENTE","TCPC_SEM_DT_VIRA_DRP","PD_SEM_CONTRATO_PROVADO","AICR_MAIOR_QUE_ICHG","BOOL_AUSENTE_APAGA_DEFAULT","INIT_SETTING_DESLIGA_ILIM_WDT","JEITA_NTC_SEM_PERFIL","FUEL_GAUGE_SOC_SEM_PROVA","VBUS_OVP_OCP_SEM_LOG","PPS_EPR_E_MARKER_DESCONHECIDOS","OFFMODE_SUSPEND_SEM_PROVA"]
EVIDENCIAS=["fonte","dt","log_pd","medicao_hw","revisao_independente"]
ESTADOS={"sem_cabo","sink_default","sink_1a5","sink_3a0","pd_contrato_fixo","pd_pps","precharge","cc_cv","terminacao","thermal_throttle","fault_latch","offmode"}
LIMITES={"aicr","ichg","vchg","ieoc","vbus_ovp","ibus_ocp","tbat_jeita","wdt","ilim","vconn_ocp"}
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
  if doc.get("prova_hw")!=0: e.append("PROVA_HW_INVENTADA")
  if doc.get("lane")!="w1-73-charger" or doc.get("kernel")!="7.3": e.append("LANE_DIVERGENTE")
 mz,es,li=bundle["matriz"],bundle["estados"],bundle["limites"]
 if mz.get("gates")!=GATES or mz.get("evidencias")!=EVIDENCIAS: e.append("MATRIZ_GATE_AUSENTE")
 pares=[(c.get("gate"),c.get("evidencia")) for c in mz.get("celulas",[])]
 if set(pares)!={(g,ev) for g in GATES for ev in EVIDENCIAS} or len(pares)!=60: e.append("MATRIZ_INCOMPLETA")
 if any(c.get("fecha_gate") is not False or c.get("status")!="ausente" or c.get("necessaria") is not True for c in mz.get("celulas",[])): e.append("MATRIZ_FECHA_SEM_EVIDENCIA")
 cod=[s.get("codigo") for s in es.get("estados",[])]
 if set(cod)!=ESTADOS or len(cod)!=len(ESTADOS): e.append("ESTADOS_INCOMPLETOS")
 if any(s.get("permite_carga") is not False for s in es.get("estados",[])): e.append("ESTADO_PERMITE_CARGA")
 if any(s.get("observado_em_hw") is not False for s in es.get("estados",[])): e.append("ESTADO_OBSERVADO_SEM_EVIDENCIA")
 if es.get("estado_atual")!="desconhecido": e.append("ESTADO_ATUAL_PROVADO_SEM_LOG")
 lcod=[x.get("codigo") for x in li.get("limites",[])]
 if set(lcod)!=LIMITES or len(lcod)!=len(LIMITES): e.append("LIMITES_INCOMPLETOS")
 for x in li.get("limites",[]):
  if x.get("valor") is not None or x.get("provado") is not False: e.append("LIMITE_INVENTADO")
  if x.get("default_seguro_provado") is not False: e.append("DEFAULT_SEGURO_SEM_PROVA")
 # cross: limite desconhecido + estado desconhecido nao compensam gates
 if any(x.get("valor") is None for x in li.get("limites",[])) and "AICR_MAIOR_QUE_ICHG" not in mz.get("gates",[]): e.append("CROSS_LIMITE_SEM_GATE")
 if es.get("estado_atual")=="desconhecido" and "PD_SEM_CONTRATO_PROVADO" not in mz.get("gates",[]): e.append("CROSS_PD_SEM_GATE")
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
