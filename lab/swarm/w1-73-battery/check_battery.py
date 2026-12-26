#!/usr/bin/env python3
"""Checker fail-closed w1-73-battery (offline, stdlib, multi-doc).
PASS = docs coerentes e ainda NO_GO_BATTERY/NAO-FLASHABLE.
authorizes_flash/authorizes_load=false sempre; prova_hw=0.
Uso: check_battery.py [--fixture fixtures/x.json] (rc 0 PASS,1 FAIL,2 erro)"""
import copy,json,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
FILES={"matriz":"matriz-gate-evidencia.json","sinais":"sinais-bateria.json","limiares":"limiares-desconhecidos.json"}
GATES=["FG_IC_DESCONHECIDO_73","DT_BATTERY_AUSENTE","PERFIL_CELULA_SEM_FONTE","SOC_SEM_CALIBRACAO","SOH_CICLOS_SEM_PROVA","NTC_JEITA_SEM_PERFIL","IMPEDANCIA_IR_SEM_MODELO","SHUTDOWN_VBAT_SEM_LIMIAR","POWER_SUPPLY_ABI_SEM_PROVA","BMS_PROTECAO_SEM_LOG","SUSPEND_OFFMODE_DRAIN_SEM_MEDICAO","CHARGER_FG_ACOPLAMENTO_SEM_PROVA"]
EVIDENCIAS=["fonte","dt","log_fg","medicao_hw","revisao_independente"]
SINAIS={"vbat","ibat","soc","soh","temp_ntc","ciclo_contagem","capacidade_full","capacidade_design","ocv","impedancia","tempo_restante","status_power_supply"}
LIMIARES={"vbat_min_shutdown","vbat_max","soc_critico","temp_min_carga","temp_max_carga","temp_shutdown","ibat_max_descarga","soh_minimo","resistencia_max","histerese_soc"}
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
  if doc.get("veredito")!="NO_GO_BATTERY": e.append("VEREDITO_GO")
  if doc.get("prova_hw")!=0: e.append("PROVA_HW_INVENTADA")
  if doc.get("lane")!="w1-73-battery" or doc.get("kernel")!="7.3": e.append("LANE_DIVERGENTE")
 mz,si,li=bundle["matriz"],bundle["sinais"],bundle["limiares"]
 if mz.get("gates")!=GATES or mz.get("evidencias")!=EVIDENCIAS: e.append("MATRIZ_GATE_AUSENTE")
 pares=[(c.get("gate"),c.get("evidencia")) for c in mz.get("celulas",[])]
 if set(pares)!={(g,ev) for g in GATES for ev in EVIDENCIAS} or len(pares)!=60: e.append("MATRIZ_INCOMPLETA")
 if any(c.get("fecha_gate") is not False or c.get("status")!="ausente" or c.get("necessaria") is not True for c in mz.get("celulas",[])): e.append("MATRIZ_FECHA_SEM_EVIDENCIA")
 cod=[s.get("codigo") for s in si.get("sinais",[])]
 if set(cod)!=SINAIS or len(cod)!=len(SINAIS): e.append("SINAIS_INCOMPLETOS")
 for s in si.get("sinais",[]):
  if s.get("valor") is not None or s.get("unidade") is not None: e.append("SINAL_INVENTADO")
  if s.get("observado_em_hw") is not False: e.append("SINAL_OBSERVADO_SEM_EVIDENCIA")
  if s.get("confiavel") is not False: e.append("SINAL_CONFIAVEL_SEM_PROVA")
 if si.get("sinal_atual")!="desconhecido": e.append("SINAL_ATUAL_PROVADO_SEM_LOG")
 lcod=[x.get("codigo") for x in li.get("limiares",[])]
 if set(lcod)!=LIMIARES or len(lcod)!=len(LIMIARES): e.append("LIMIARES_INCOMPLETOS")
 for x in li.get("limiares",[]):
  if x.get("valor") is not None or x.get("provado") is not False: e.append("LIMIAR_INVENTADO")
  if x.get("default_seguro_provado") is not False: e.append("DEFAULT_SEGURO_SEM_PROVA")
 # cross: sinal/limiar desconhecidos nao compensam gates; SOC sem calibracao
 # nao pode sustentar shutdown nem terminacao do charger
 if any(s.get("valor") is None for s in si.get("sinais",[])) and "SOC_SEM_CALIBRACAO" not in mz.get("gates",[]): e.append("CROSS_SOC_SEM_GATE")
 if any(x.get("valor") is None for x in li.get("limiares",[])) and "SHUTDOWN_VBAT_SEM_LIMIAR" not in mz.get("gates",[]): e.append("CROSS_SHUTDOWN_SEM_GATE")
 if si.get("sinal_atual")=="desconhecido" and "CHARGER_FG_ACOPLAMENTO_SEM_PROVA" not in mz.get("gates",[]): e.append("CROSS_CHARGER_FG_SEM_GATE")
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
 print(json.dumps({"resultado":"PASS_NO_GO" if not erros else "FAIL","veredito":"NO_GO_BATTERY","rotulo":"NAO-FLASHABLE","authorizes_load":False,"authorizes_flash":False,"erros":erros},ensure_ascii=False))
 return 0 if not erros else 1
if __name__=="__main__": sys.exit(main(sys.argv[1:]))
