#!/usr/bin/env python3
"""Fail-closed audit: MT6368/MT6685 rails vs DTS consumers (rodin 7.3).
NAO-FLASHABLE/HW=0. PASS = descricao continua desligada e coerente;
nunca autoriza ligar rail. Uso: check_regulator_rails.py <dts-dir> [--json]"""
import re,sys,json,pathlib,collections
EXPECTED_RAILS={f"mt6368_vbuck{i}" for i in range(1,7)}|{
 "mt6368_vusb","mt6368_vaux18","mt6368_vrf13_aif","mt6368_vrf18_aif",
 "mt6368_vant18","mt6368_vibr","mt6368_vio28","mt6368_vfp","mt6368_vtp",
 "mt6368_vmch","mt6368_vmc","mt6368_vaud18","mt6368_vcn33_1",
 "mt6368_vcn33_2","mt6368_vefuse","mt6368_vmch_eint_high","mt6368_vmch_eint_low"}
# Consumidores so em comentario (vendor) -> supply faltante em codigo.
COMMENT_CONSUMERS={
 "mt6368_vbuck2":"apu vapu","mt6368_vfp":"fingerprint vfp-supply",
 "mt6368_vibr":"fingerprint vibr-supply + panel vibr30-supply",
 "mt6368_vio28":"panel vio18-supply + sensors pwm-supply",
 "mt6368_vtp":"touch iovdd/iovdd_focal-supply",
 "mt6368_vmch_eint_high":"mmc1/mmc2 supply (vendor)",
 "mt6368_vmc":"mmc1 supply (vendor)",
 "mt6368_vrf18_aif":"SX9373 SAR (vendor always-on 1.8V, NAO reproduzir)"}
MISSING_PROVIDERS={"mt6363_vbuck2":"apu vcore","mt6363_vsram_apu":"apu vsram",
 "mt6363_vufs18":"fingerprint vufs18-supply","mt6363_vio18":"mmc2 supply",
 "mt6363_vemc":"ufshci supply"}
def strip(t): return re.sub(r'//.*','',re.sub(r'/\*.*?\*/','',t,flags=re.S))
def audit(root):
 root=pathlib.Path(root); # *-shape.dts: shapes standalone p/ dtc, fora da serie/Makefile;
 # labels duplicados neles nao sao da arvore real.
 files=sorted(f for f in root.glob("*.dts*") if not f.name.endswith("-shape.dts"))
 if not files: return {"verdict":"FAIL","errors":[f"sem DTS em {root}"]}
 defined=collections.defaultdict(list); refs=collections.defaultdict(list)
 supplies=[]; errors=[]; rails={}
 for f in files:
  raw=f.read_text(errors='ignore'); code=strip(raw)
  if '/*' in re.sub(r'/\*.*?\*/','',raw,flags=re.S): errors.append(f"{f.name}: comentario /* nao fechado/aninhado")
  for m in re.finditer(r'(?m)^\s*([A-Za-z_]\w*)\s*:\s*[\w@.,+-]+\s*\{',code):
   defined[m.group(1)].append(f.name)
  for m in re.finditer(r'&([A-Za-z_]\w*)',code): refs[m.group(1)].append(f.name)
  for m in re.finditer(r'([\w-]+-supply)\s*=\s*<&(\w+)>',code):
   supplies.append({"file":f.name,"prop":m.group(1),"rail":m.group(2)})
  for kw in ("regulator-always-on","regulator-boot-on"):
   if kw in code: errors.append(f"{f.name}: {kw} em codigo (proibido nesta fase)")
  # blocos de rail mt6368_*: min/max
  for m in re.finditer(r'(mt6368_\w+)\s*:\s*[\w-]+\s*\{(.*?)\};',code,re.S):
   mn=re.search(r'regulator-min-microvolt\s*=\s*<(\d+)>',m.group(2))
   mx=re.search(r'regulator-max-microvolt\s*=\s*<(\d+)>',m.group(2))
   if mn and mx and f.name=="mt6899.dtsi":
    rails[m.group(1)]=(int(mn.group(1)),int(mx.group(1)))
   elif mn and mx: # override de placa: tem de caber no range do SoC
    pass
 for lab,fs in defined.items():
  if len(fs)>1 and lab.startswith(("mt6368","mt6685")):
   errors.append(f"label duplicado {lab}: {fs}")
 orphans=sorted(k for k in refs if k not in defined)
 if orphans: errors.append(f"refs orfas em codigo: {orphans}")
 for s in supplies:
  if s["rail"] not in defined: errors.append(f"supply p/ label inexistente: {s}")
 missing_rails=sorted(EXPECTED_RAILS-set(rails)); extra=sorted(set(rails)-EXPECTED_RAILS)
 if missing_rails: errors.append(f"rails MT6368 sumiram: {missing_rails}")
 if extra: errors.append(f"rails MT6368 novos sem auditoria: {extra}")
 for lab,(mn,mx) in rails.items():
  if not (0<mn<=mx<=6000000): errors.append(f"{lab}: range invalido {mn}..{mx}")
 # cadeia desligada: spmi/mt6685_mfd/mt6685_rtc/mt6368 nunca okay
 allcode="\n".join(strip(f.read_text(errors='ignore')) for f in files)
 for lab in ("spmi","mt6685_mfd","mt6685_rtc","mt6368"):
  for m in re.finditer(r'&'+lab+r'\s*\{(.*?)\};',allcode,re.S):
   if '"okay"' in m.group(1): errors.append(f"&{lab} status=okay (flip proibido)")
  if lab not in defined: errors.append(f"label da cadeia ausente: {lab}")
  # status okay na DEFINICAO (nao so override) tambem e flip.
  for m in re.finditer(r'(?m)^\s*'+lab+r'\s*:\s*[\w@.,+-]+\s*\{',allcode):
   depth=0; end=m.end()-1
   for k in range(m.end()-1,len(allcode)):
    depth+=allcode[k]=="{"; depth-=allcode[k]=="}"
    if depth==0: end=k; break
   if '"okay"' in allcode[m.start():end]:
    errors.append(f"{lab} definicao com status=okay (flip proibido)")
 # overrides de placa dentro do range SoC
 rodin=strip((root/"mt6899-rodin.dts").read_text(errors='ignore')) if (root/"mt6899-rodin.dts").exists() else ""
 for m in re.finditer(r'&(mt6368_\w+)\s*\{(.*?)\};',rodin,re.S):
  mn=re.search(r'min-microvolt\s*=\s*<(\d+)>',m.group(2)); mx=re.search(r'max-microvolt\s*=\s*<(\d+)>',m.group(2))
  if mn and mx and m.group(1) in rails:
   lo,hi=rails[m.group(1)]
   if int(mn.group(1))<lo or int(mx.group(1))>hi or int(mn.group(1))>int(mx.group(1)):
    errors.append(f"override {m.group(1)} fora do range SoC {lo}..{hi}")
 unref=sorted(r for r in rails if r not in refs)
 blockers=[f"provider ausente {k} ({v})" for k,v in sorted(MISSING_PROVIDERS.items())]
 blockers+=[f"supply so em comentario: {k} -> {v}" for k,v in sorted(COMMENT_CONSUMERS.items())]
 blockers+=[f"{len(unref)}/{len(rails)} rails sem consumidor em codigo: ligar SPMI/MT6368 "
            "faria o regulator core poder desligar rail 'unused' (risco CPU/firmware)"]
 blockers+=["MT6685 sem nenhum regulator descrito (so MFD+RTC disabled); "
            "mt6685-consys citado em connsys sem no",
            "nenhum vin-supply descrito; ranges LDO genericos 1.2-3.5/0.6-2.1V nao medidos",
            "sem constraint de placa p/ vtp/vfp/vrf18_aif (1.8V vendor)"]
 return {"verdict":"FAIL" if errors else "PASS_DISABLED_COHERENT",
  "flashable":False,"hw_percent":0,"authorizes_flip":False,
  "files":len(files),"rails_mt6368":len(rails),"rails":dict(sorted(rails.items())),
  "supplies_in_code":supplies,"always_on_in_code":0,
  "orphan_refs_in_code":orphans,"unreferenced_rails":unref,
  "missing_providers":MISSING_PROVIDERS,"comment_only_consumers":COMMENT_CONSUMERS,
  "errors":errors,"blockers_before_any_flip":blockers}
if __name__=="__main__":
 args=[a for a in sys.argv[1:] if a!="--json"]
 if len(args)!=1: print(__doc__); sys.exit(2)
 r=audit(args[0])
 print(json.dumps(r,indent=1,ensure_ascii=False) if "--json" in sys.argv
       else f"{r['verdict']} rails={r.get('rails_mt6368')} supplies={len(r.get('supplies_in_code',[]))} "
            f"orfaos={r.get('orphan_refs_in_code')} erros={r['errors']}")
 sys.exit(0 if r["verdict"].startswith("PASS") else 1)
