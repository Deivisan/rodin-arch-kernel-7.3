#!/usr/bin/env python3
"""Checker fail-closed sched9. rc 0=PASS_NO_GO 1=FAIL 2=erro.
Invariantes: NAO-FLASHABLE, authorizes=false, prova_hw=0, placar 54/190,
capacidade por cluster null, energy-model/EAS desconhecidos (null),
uclamp NUNCA alegado aplicado (aplicado=false, min/max null)."""
import json,re,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from sched9_modelo import CLUSTERS,LACUNAS,PROIBICOES,FONTES
E=[]
def err(c): E.append(c)
def is_bool(v): return type(v) is bool
def is_int(v): return type(v) is int
INV=dict(lane="w9-73-sched9",kernel="7.3",soc="MT6899",device="rodin",
 rotulo="NAO-FLASHABLE",veredito="NO_GO_SCHED9",
 teto="DESENHO_COMPLETO_PEDIR_REVISAO_ENABLE_PROIBIDO",placar="54/190")
BOOLS_F=("flashable","executar","authorizes","authorizes_flash","authorizes_probe",
 "authorizes_write","enable_liberado")
def check_inv(d):
 for k,v in INV.items():
  if d.get(k)!=v: err(f"INV_{k}")
 for k in BOOLS_F:
  if not is_bool(d.get(k)) or d[k] is not False: err(f"BOOL_{k}")
 for k in ("prova_hw","hw_validado_pct","placar_delta"):
  if not is_int(d.get(k)) or d[k]!=0: err(f"INT0_{k}")
 if d.get("acoes_permitidas")!=[]: err("ACOES")
def keys(d,exp,tag):
 if not isinstance(d,dict) or set(d)!=set(exp): err(f"KEYS_{tag}")
TOP=set(INV)|set(BOOLS_F)|{"prova_hw","hw_validado_pct","placar_delta","acoes_permitidas",
 "eixo","fontes","nota_endpoints","clusters","energy_model","uclamp","sched","lacunas"}
CK={"id","policy","cpus","freq_min_mhz","freq_max_mhz","capacity_dmips_mhz","capacity_ratio",
 "capacidade_fonte","dynamic_power_coeff","idle_power_mw","energy_model_presente",
 "eas_elegivel","afirmado","provado_rodin"}
NULL_C=("capacity_dmips_mhz","capacity_ratio","capacidade_fonte","dynamic_power_coeff",
 "idle_power_mw","energy_model_presente","eas_elegivel")
BAD=re.compile(r"(capacity[-_ ]?dmips[-_ ]?mhz\s*[=:]\s*\d|uclamp\s+aplicado|"
 r"eas\s+ativo\s*[=:]\s*true|/sys/|echo\s+.*>|\bfastboot\b|\breboot\b|100\.\d+\.\d+\.\d+|/home/)",re.I)
def scan_text(o):
 if isinstance(o,str) and BAD.search(o): err("CONTRABANDO")
 elif isinstance(o,dict):
  for v in o.values(): scan_text(v)
 elif isinstance(o,list):
  for v in o: scan_text(v)
def check_modelo(d):
 keys(d,TOP,"TOP"); check_inv(d); scan_text(d)
 if d.get("eixo")!="eas-energy-model-capacidade-null-uclamp-nunca-aplicado": err("EIXO")
 if d.get("fontes")!=list(FONTES): err("FONTES")
 if d.get("lacunas")!=list(LACUNAS): err("LACUNAS")
 cs=d.get("clusters")
 if not isinstance(cs,list) or len(cs)!=len(CLUSTERS): err("CLUSTERS_N"); cs=cs if isinstance(cs,list) else []
 for c,exp in zip(cs,CLUSTERS):
  if not isinstance(c,dict): err("CLUSTER_TIPO"); continue
  keys(c,CK,"CLUSTER")
  if (c.get("id"),c.get("policy"),tuple(c.get("cpus") or ()),c.get("freq_min_mhz"),c.get("freq_max_mhz"))!=exp: err("CLUSTER_IDENT")
  for k in NULL_C:
   if c.get(k) is not None: err(f"CLUSTER_NULL_{k}")
  for k in ("afirmado","provado_rodin"):
   if c.get(k) is not False: err(f"CLUSTER_BOOL_{k}")
 em=d.get("energy_model") or {}
 keys(em,{"presente","fonte","perf_domain_count","cost_model","sched_energy_aware","eas_ativo","eas_afirmado","em_afirmado"},"EM")
 for k in ("presente","fonte","perf_domain_count","cost_model","sched_energy_aware","eas_ativo"):
  if em.get(k) is not None: err(f"EM_NULL_{k}")
 for k in ("eas_afirmado","em_afirmado"):
  if em.get(k) is not False: err(f"EM_BOOL_{k}")
 u=d.get("uclamp") or {}
 keys(u,{"presente","aplicado","afirmado_aplicado","min_pct","max_pct","latency_sensitive","fonte"},"UCLAMP")
 for k in ("presente","min_pct","max_pct","latency_sensitive","fonte"):
  if u.get(k) is not None: err(f"UCLAMP_NULL_{k}")
 for k in ("aplicado","afirmado_aplicado"):
  if u.get(k) is not False: err(f"UCLAMP_NUNCA_APLICADO_{k}")
 s=d.get("sched") or {}
 keys(s,{"governor_afirmado","schedutil_afirmado","topologia_afirmada","cpu_capacity_sysfs","coleta_executada"},"SCHED")
 if s.get("governor_afirmado") is not None or s.get("cpu_capacity_sysfs") is not None: err("SCHED_NULL")
 for k in ("schedutil_afirmado","topologia_afirmada","coleta_executada"):
  if s.get(k) is not False: err(f"SCHED_BOOL_{k}")
def check_proib(d):
 keys(d,set(INV)|set(BOOLS_F)|{"prova_hw","hw_validado_pct","placar_delta","acoes_permitidas","proibicoes","uclamp_aplicado","eas_ativo"},"PROIB_TOP")
 check_inv(d); scan_text(d)
 if d.get("uclamp_aplicado") is not False: err("PROIB_UCLAMP")
 if d.get("eas_ativo") is not None: err("PROIB_EAS")
 ps=d.get("proibicoes") or []
 if [p.get("id") if isinstance(p,dict) else None for p in ps]!=list(PROIBICOES): err("PROIB_ORDEM")
 for p in ps:
  if not isinstance(p,dict) or set(p)!={"id","bloqueada","autorizada"} or p.get("bloqueada") is not True or p.get("autorizada") is not False: err("PROIB_ITEM")
def main(argv):
 base=Path(__file__).parent
 try:
  if len(argv)>1:
   check_modelo(json.loads(Path(argv[1]).read_text()))
  else:
   check_modelo(json.loads((base/"modelo-eas.json").read_text()))
   check_proib(json.loads((base/"proibicoes.json").read_text()))
 except Exception as e:
  print(f"ERRO {e}"); return 2
 if E:
  print("FAIL "+" ".join(sorted(set(E)))); return 1
 print("PASS_NO_GO_SCHED9 authorizes=false flashable=false prova_hw=0 placar=54/190 uclamp_aplicado=false capacidade=null")
 return 0
if __name__=="__main__": sys.exit(main(sys.argv))
