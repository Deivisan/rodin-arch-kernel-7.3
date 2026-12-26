#!/usr/bin/env python3
"""Checker fail-closed da lane w1-73-vpu (VPU rodin/MT6899, kernel 7.3).

Valida manifesto JSON de *desenho* offline. Nao executa hardware, nao
autoriza flash e nao prova codec/driver: campo desconhecido, tipo errado
(bool como int, "false" como string), evidencia fraca ou afirmacao sem
gate correspondente reprova. Veredito unico: NAO-FLASHABLE, G5 bloqueado.
Uso: check_vpu.py <manifesto.json> [...] -> exit 0 se todos passam.
"""
import json, re, sys
from pathlib import Path

LANE, KERNEL, VERDICT = "w1-73-vpu", "7.3", "NAO-FLASHABLE"
TOP_KEYS = {"lane","kernel_target","claimed_verdict","flashable",
  "authorizes_flash","executes_hardware","vpu","subsystems","userspace",
  "gates","score","forbidden_actions"}
VPU_KEYS = {"soc","device","block_model","encoder_status","decoder_status",
  "compatible","compatible_status","driver_candidate","driver_support_status",
  "firmware","codec_profiles","codec_status","max_width","max_height",
  "instance_count"}
FIRMWARE_KEYS = {"status","name","sha256"}
SUBSYSTEMS = ("clocks","power-domain","iommu-smi","reset","opp-devfreq","thermal")
SUBSYSTEM_KEYS = {"status","evidence"}
USERSPACE_KEYS = {"stack","status","evidence"}
GATE_KEYS = {"id","name","status","evidence"}
EVIDENCE_KEYS = {"kind","ref","sha256","rc"}
SCORE_KEYS = {"offline_percent","hw_percent"}
GATE_NAMES = {"G0":"inventory","G1":"dt-compatible","G2":"clocks-power-iommu",
  "G3":"driver-firmware","G4":"codec-userspace-opp-thermal",
  "G5":"flash-authorization"}
FORBIDDEN = {"flash","reboot","ufs-write","gpt-write","dl0-playback",
  "stream-playback"}
STATUS = {"unknown","blocked","verified-offline"}
GATE_STATUS = {"pending","blocked","pass-offline"}
EVIDENCE_KINDS = {"doc","dts","header","primary-source","log","test"}
HASH_KINDS = {"dts","header","primary-source"}
SHA_RE = re.compile(r"^[0-9a-f]{64}$")
COMPAT_RE = re.compile(r"^[a-z0-9]+(,[a-z0-9._-]+)+$")
CODEC_RE = re.compile(r"^(h264|h265|vp9|av1|jpeg|mpeg2|mpeg4):(decode|encode)$")
IP_RE = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
LEAK_RE = re.compile(r"(/home/|/Users/|\.env\b|token|secret|password|passwd"
  r"|api[_-]?key|\.pyc\b|BEGIN [A-Z ]*PRIVATE KEY)", re.IGNORECASE)

def _is_int(v): return isinstance(v,int) and not isinstance(v,bool)
def _is_str(v): return isinstance(v,str) and v!="" and v==v.strip()

def _scan(obj,path,errs):
    if isinstance(obj,str):
        if IP_RE.search(obj): errs.append(f"{path}: IP literal proibido")
        if LEAK_RE.search(obj): errs.append(f"{path}: vazamento proibido")
    elif isinstance(obj,dict):
        for k,v in obj.items(): _scan(v,f"{path}.{k}",errs)
    elif isinstance(obj,list):
        for i,v in enumerate(obj): _scan(v,f"{path}[{i}]",errs)

def _evidence(ev,path,errs,require_hash=False):
    if not isinstance(ev,list):
        errs.append(f"{path}: evidence deve ser lista"); return False
    strong=False
    for i,item in enumerate(ev):
        p=f"{path}[{i}]"
        if not isinstance(item,dict) or set(item)!=EVIDENCE_KEYS:
            errs.append(f"{p}: chaves exatas {sorted(EVIDENCE_KEYS)}"); continue
        if item["kind"] not in EVIDENCE_KINDS:
            errs.append(f"{p}.kind: fora do enum")
        ref=item["ref"]
        if not _is_str(ref) or ref.startswith("/") or ".." in ref.split("/"):
            errs.append(f"{p}.ref: caminho relativo limpo obrigatorio")
        sha=item["sha256"]
        if sha is not None and not (isinstance(sha,str) and SHA_RE.match(sha)):
            errs.append(f"{p}.sha256: 64 hex minusculos ou null")
        if item["kind"] in HASH_KINDS and sha is None:
            errs.append(f"{p}.sha256: obrigatorio p/ kind={item['kind']}")
        if require_hash and sha is None:
            errs.append(f"{p}.sha256: obrigatorio p/ sustentar verificado")
        rc=item["rc"]
        if not _is_int(rc) or rc<0:
            errs.append(f"{p}.rc: int >= 0 (bool nao vale)")
        elif rc==0 and (sha is not None or not require_hash):
            strong=True
    return strong

def validate(m):
    errs=[]
    if not isinstance(m,dict): return ["manifesto: objeto JSON obrigatorio"]
    if set(m)!=TOP_KEYS:
        errs.append(f"topo: chaves exatas {sorted(TOP_KEYS)}")
        if not TOP_KEYS.issubset(m): return errs
    _scan(m,"$",errs)
    if m.get("lane")!=LANE: errs.append(f"lane: deve ser {LANE!r}")
    if m.get("kernel_target")!=KERNEL: errs.append("kernel_target: deve ser '7.3'")
    if m.get("claimed_verdict")!=VERDICT:
        errs.append(f"claimed_verdict: unico aceito {VERDICT!r}")
    for f in ("flashable","authorizes_flash","executes_hardware"):
        if m.get(f) is not False: errs.append(f"{f}: deve ser false (bool)")

    v=m.get("vpu")
    if not isinstance(v,dict) or set(v)!=VPU_KEYS:
        errs.append(f"vpu: chaves exatas {sorted(VPU_KEYS)}")
        v=v if isinstance(v,dict) else {}
    if v.get("soc")!="MT6899": errs.append("vpu.soc: deve ser 'MT6899'")
    if v.get("device")!="rodin": errs.append("vpu.device: deve ser 'rodin'")
    # Modelo de bloco nao se inventa: unknown ou nome com suporte verificado.
    support=v.get("driver_support_status")
    if v.get("block_model")!="unknown" and not _is_str(v.get("block_model")):
        errs.append("vpu.block_model: 'unknown' ou string limpa")
    if v.get("block_model") not in (None,"unknown") \
            and support!="verified-primary-source":
        errs.append("vpu.block_model: nome afirmado sem fonte primaria")
    for blk in ("encoder_status","decoder_status"):
        if v.get(blk) not in ("unknown","absent-verified","present-verified"):
            errs.append(f"vpu.{blk}: enum unknown/absent-verified/present-verified")
        if v.get(blk)!="unknown" and support!="verified-primary-source":
            errs.append(f"vpu.{blk}: afirmado sem fonte primaria verificada")
    for num in ("max_width","max_height","instance_count"):
        val=v.get(num)
        if val is not None and not (_is_int(val) and val>0):
            errs.append(f"vpu.{num}: null ou int > 0")
        if val is not None and v.get("codec_status")!="verified-primary-source":
            errs.append(f"vpu.{num}: numero sem codec verificado em fonte primaria")

    compat, cstatus = v.get("compatible"), v.get("compatible_status")
    if cstatus not in ("unverified","verified-primary-source"):
        errs.append("vpu.compatible_status: enum invalido")
    if not isinstance(compat,list) or any(
            not isinstance(c,str) or not COMPAT_RE.match(c) for c in compat or []):
        errs.append("vpu.compatible: lista de 'vendor,modelo' minusculos"); compat=[]
    if len(set(compat))!=len(compat): errs.append("vpu.compatible: duplicado")
    if compat and cstatus!="verified-primary-source":
        errs.append("vpu.compatible: string afirmada sem fonte primaria")
    if cstatus=="verified-primary-source" and not compat:
        errs.append("vpu.compatible: verificado exige ao menos uma string")

    driver=v.get("driver_candidate")
    if driver not in ("undecided","v4l2-m2m","vendor-vcodec"):
        errs.append("vpu.driver_candidate: enum undecided/v4l2-m2m/vendor-vcodec")
    if support not in ("unverified","verified-primary-source","unsupported"):
        errs.append("vpu.driver_support_status: enum invalido")
    if driver=="undecided" and support=="verified-primary-source":
        errs.append("vpu: suporte verificado exige driver definido")
    if support=="unsupported" and driver!="undecided":
        errs.append("vpu: driver unsupported nao pode ser o candidato")

    codecs, codec_status = v.get("codec_profiles"), v.get("codec_status")
    if codec_status not in ("unverified","verified-primary-source"):
        errs.append("vpu.codec_status: enum invalido")
    if not isinstance(codecs,list) or any(
            not isinstance(c,str) or not CODEC_RE.match(c) for c in codecs or []):
        errs.append("vpu.codec_profiles: lista 'codec:decode|encode'"); codecs=[]
    if len(set(codecs))!=len(codecs): errs.append("vpu.codec_profiles: duplicado")
    if codecs and codec_status!="verified-primary-source":
        errs.append("vpu.codec_profiles: codec afirmado sem fonte primaria")
    if codec_status=="verified-primary-source" and not codecs:
        errs.append("vpu.codec_profiles: verificado exige ao menos um perfil")
    # Decode nao prova encode e vice-versa: cada direcao e perfil proprio;
    # encode afirmado com encoder unknown/absent e contradicao.
    if any(c.endswith(":encode") for c in codecs) \
            and v.get("encoder_status")!="present-verified":
        errs.append("vpu: perfil encode exige encoder present-verified")
    if any(c.endswith(":decode") for c in codecs) \
            and v.get("decoder_status")!="present-verified":
        errs.append("vpu: perfil decode exige decoder present-verified")

    fw=v.get("firmware")
    if not isinstance(fw,dict) or set(fw)!=FIRMWARE_KEYS:
        errs.append(f"vpu.firmware: chaves exatas {sorted(FIRMWARE_KEYS)}")
        fw=fw if isinstance(fw,dict) else {}
    if fw.get("status") not in ("unknown","missing","present-verified",
                                 "not-required-verified"):
        errs.append("vpu.firmware.status: enum invalido")
    if fw.get("status")=="present-verified":
        if not _is_str(fw.get("name")) or "/" in fw["name"]:
            errs.append("vpu.firmware.name: basename obrigatorio se presente")
        if not (isinstance(fw.get("sha256"),str) and SHA_RE.match(fw["sha256"])):
            errs.append("vpu.firmware.sha256: 64 hex obrigatorio se presente")
    elif fw.get("name") is not None or fw.get("sha256") is not None:
        errs.append("vpu.firmware: nome/hash so com present-verified")
    if fw.get("status")=="not-required-verified" \
            and support!="verified-primary-source":
        errs.append("vpu.firmware: dispensar firmware exige fonte primaria")

    subs=m.get("subsystems")
    if not isinstance(subs,dict) or set(subs)!=set(SUBSYSTEMS):
        errs.append(f"subsystems: exatos {list(SUBSYSTEMS)}")
        subs=subs if isinstance(subs,dict) else {}
    verified_subs=0
    for name in SUBSYSTEMS:
        s=subs.get(name)
        if not isinstance(s,dict) or set(s)!=SUBSYSTEM_KEYS:
            errs.append(f"subsystems.{name}: chaves exatas"); continue
        if s["status"] not in STATUS:
            errs.append(f"subsystems.{name}.status: enum invalido")
        strong=_evidence(s["evidence"],f"subsystems.{name}.evidence",errs,
                         require_hash=(s["status"]=="verified-offline"))
        if s["status"]=="verified-offline":
            verified_subs+=1
            if not strong:
                errs.append(f"subsystems.{name}: verificado exige rc=0 com hash")

    us=m.get("userspace")
    if not isinstance(us,dict) or set(us)!=USERSPACE_KEYS:
        errs.append(f"userspace: chaves exatas {sorted(USERSPACE_KEYS)}")
        us=us if isinstance(us,dict) else {}
    if us.get("stack") not in ("undecided","v4l2","gstreamer","vendor-blob"):
        errs.append("userspace.stack: enum invalido")
    if us.get("status") not in STATUS: errs.append("userspace.status: enum invalido")
    if us.get("stack")=="undecided" and us.get("status")=="verified-offline":
        errs.append("userspace: verificado exige stack definida")
    if us.get("stack") in ("v4l2","gstreamer") \
            and us.get("status")=="verified-offline" and driver!="v4l2-m2m":
        errs.append("userspace v4l2/gstreamer verificado exige driver v4l2-m2m")
    us_strong=_evidence(us.get("evidence"),"userspace.evidence",errs,
        require_hash=(us.get("status")=="verified-offline")) \
        if "evidence" in us else False
    if us.get("status")=="verified-offline" and not us_strong:
        errs.append("userspace: verificado exige evidencia rc=0 com hash")

    gates=m.get("gates"); gate_status={}
    if not isinstance(gates,list) or len(gates)!=6:
        errs.append("gates: lista com exatamente G0..G5")
        gates=gates if isinstance(gates,list) else []
    for i,g in enumerate(gates):
        gid=f"G{i}"
        if not isinstance(g,dict) or set(g)!=GATE_KEYS:
            errs.append(f"gates[{i}]: chaves exatas"); continue
        if g["id"]!=gid or g["name"]!=GATE_NAMES[gid]:
            errs.append(f"gates[{i}]: deve ser {gid}/{GATE_NAMES[gid]}")
        if g["status"] not in GATE_STATUS:
            errs.append(f"gates[{i}].status: enum invalido")
        gate_status[gid]=g["status"]
        strong=_evidence(g["evidence"],f"gates[{i}].evidence",errs)
        if g["status"]=="pass-offline" and not strong:
            errs.append(f"{gid}: pass-offline exige evidencia rc=0")
    if gate_status.get("G5")!="blocked":
        errs.append("G5: flash-authorization sempre blocked nesta lane")
    for i in range(1,5):
        if gate_status.get(f"G{i}")=="pass-offline":
            for j in range(i):
                if gate_status.get(f"G{j}")!="pass-offline":
                    errs.append(f"G{i}: pass sem G{j} pass (gate pulado)")

    def sub_ok(n):
        s=subs.get(n); return isinstance(s,dict) and s.get("status")=="verified-offline"
    if cstatus=="verified-primary-source" and gate_status.get("G1")!="pass-offline":
        errs.append("compatible verificado exige G1 pass-offline")
    if gate_status.get("G1")=="pass-offline" and cstatus!="verified-primary-source":
        errs.append("G1 pass exige compatible verificado em fonte primaria")
    for n in ("clocks","power-domain","iommu-smi","reset"):
        if sub_ok(n) and gate_status.get("G2")!="pass-offline":
            errs.append(f"subsystems.{n} verificado exige G2 pass-offline")
    if gate_status.get("G2")=="pass-offline" and not all(
            sub_ok(n) for n in ("clocks","power-domain","iommu-smi","reset")):
        errs.append("G2 pass exige clocks/power-domain/iommu-smi/reset verificados")
    if support=="verified-primary-source" and gate_status.get("G3")!="pass-offline":
        errs.append("suporte de driver verificado exige G3 pass-offline")
    if gate_status.get("G3")=="pass-offline" and not (
            support=="verified-primary-source"
            and fw.get("status") in ("present-verified","not-required-verified")):
        errs.append("G3 pass exige driver verificado + firmware resolvido")
    for n in ("opp-devfreq","thermal"):
        if sub_ok(n) and gate_status.get("G4")!="pass-offline":
            errs.append(f"subsystems.{n} verificado exige G4 pass-offline")
    if us.get("status")=="verified-offline" and gate_status.get("G4")!="pass-offline":
        errs.append("userspace verificado exige G4 pass-offline")
    if codec_status=="verified-primary-source" and gate_status.get("G4")!="pass-offline":
        errs.append("codec verificado exige G4 pass-offline")
    if gate_status.get("G4")=="pass-offline" and not (
            us.get("status")=="verified-offline"
            and codec_status=="verified-primary-source"
            and sub_ok("opp-devfreq") and sub_ok("thermal")):
        errs.append("G4 pass exige userspace+codec+opp-devfreq+thermal verificados")

    score=m.get("score")
    if not isinstance(score,dict) or set(score)!=SCORE_KEYS:
        errs.append(f"score: chaves exatas {sorted(SCORE_KEYS)}")
        score=score if isinstance(score,dict) else {}
    off,hw=score.get("offline_percent"),score.get("hw_percent")
    if not _is_int(off) or not 0<=off<=100:
        errs.append("score.offline_percent: int 0..100 (bool nao vale)")
    if not _is_int(hw) or hw!=0:
        errs.append("score.hw_percent: 0 nesta lane (sem prova de hardware)")
    pass_gates=sum(1 for i in range(5) if gate_status.get(f"G{i}")=="pass-offline")
    expected=round(verified_subs/len(SUBSYSTEMS)*60 + pass_gates/5*40)
    if _is_int(off) and off!=expected:
        errs.append(f"score.offline_percent: esperado {expected}, veio {off}")
    forb=m.get("forbidden_actions")
    if not isinstance(forb,list) or set(forb)!=FORBIDDEN or len(forb)!=len(FORBIDDEN):
        errs.append(f"forbidden_actions: conjunto exato {sorted(FORBIDDEN)}")
    return errs

def main(argv):
    if len(argv)<2:
        print("uso: check_vpu.py <manifesto.json> [...]",file=sys.stderr); return 2
    rc=0
    for arg in argv[1:]:
        try: data=json.loads(Path(arg).read_text(encoding="utf-8"))
        except (OSError,UnicodeDecodeError,json.JSONDecodeError) as e:
            print(f"FAIL {arg}: ilegivel/invalido ({e.__class__.__name__})"); rc=1; continue
        errs=validate(data)
        if errs:
            rc=1; print(f"FAIL {arg}")
            for e in errs: print(f"  - {e}")
        else: print(f"PASS {arg} ({VERDICT})")
    return rc

if __name__=="__main__":
    raise SystemExit(main(sys.argv))
