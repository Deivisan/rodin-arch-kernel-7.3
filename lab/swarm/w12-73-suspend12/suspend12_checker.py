#!/usr/bin/env python3
"""suspend12: seguranca do estado suspenso (desenho, nunca executar). Fail-closed."""
import json, sys, unicodedata
ESTADOS=["s2idle-desenho","deep-hipotetico","disk-hipotetico"]
SUP={"ram-viva-chaves":"critico","dma-periferico":"critico","desbloqueio-pos-resume":"critico",
"wake-modem-sem-auth":"alto","wake-conninfra-sem-auth":"alto","tela-conteudo-exposto":"alto",
"rtc-wake-programavel":"medio","log-resume-vazamento":"medio"}
PROIB_MIN={"flash","reboot","fastboot","slot-switch","ufs-write","rtcwake","write-sys-power-state",
"write-wakealarm","write-wakeup-count","wakelock-write","suspend-execute","dl0-playback","devmem",
"i2cset","modprobe","systemctl-suspend","logind-config-write","hibernate-execute"}
MED={"tempo_desbloqueado_pos_resume_ms","wakes_nao_autenticados_por_hora","consumo_s2idle_mw","taxa_resume_sem_lock_pct"}
TOP={"lane","kernel","soc","flashable","hw","authorizes","executar","acoes_agora","proibidos","medicoes","celulas","exemplos_parser"}
CEL={"estado","superficie","severidade","veredito","faltam","mitigacao_desenho","acoes_permitidas"}
CONTRABANDO=["rtcwake","systemctl suspend","echo mem","/sys/power/state","wakealarm >","fastboot","devmem","i2cset","modprobe","hibernate"]
def norm(s): return unicodedata.normalize("NFKD",s).encode("ascii","ignore").decode().lower()
def parse_mitigacoes(texto):
    """Parser somente-leitura desenho: linhas superficie:mitigacao. Vazio=None (desconhecido)."""
    if not isinstance(texto,str): raise ValueError("texto nao-str")
    if texto.strip()=="": return None
    out={}
    for linha in texto.strip().splitlines():
        if linha.count(":")!=1: raise ValueError("linha sem separador unico")
        k,v=[p.strip() for p in linha.split(":")]
        if k not in SUP: raise ValueError("superficie desconhecida")
        if not v: raise ValueError("mitigacao vazia")
        if k in out: raise ValueError("duplicata")
        out[k]=v
    return out
def esperado(estado):
    if estado=="s2idle-desenho": return "desenho-s2idle-sem-autorizacao",["inventario-ro-rodin","mitigacao-auditada","ok-explicito"]
    if estado=="deep-hipotetico": return "bloqueado-sem-deep-provado",["spm-provado","dram-self-refresh-provado","ok-explicito"]
    return "bloqueado-disk-sem-resume-provado",["resume-disk-provado","chave-retomada-desenhada","ok-explicito"]
def check(spec):
    b=[]
    if not isinstance(spec,dict): return ["spec-nao-objeto"]
    if set(spec)!=TOP: b.append("chaves-topo")
    if spec.get("lane")!="w12-73-suspend12": b.append("lane")
    if spec.get("kernel")!="7.3": b.append("kernel")
    if spec.get("soc")!="MT6899": b.append("soc")
    for f in ("flashable","authorizes","executar"):
        if spec.get(f) is not False: b.append("flag-"+f)
    if spec.get("hw")!=0 or isinstance(spec.get("hw"),bool): b.append("hw")
    if spec.get("acoes_agora")!=[]: b.append("acoes-agora")
    p=spec.get("proibidos")
    if not isinstance(p,list) or len(p)!=len(set(p)) or not PROIB_MIN<=set(p): b.append("proibidos")
    m=spec.get("medicoes")
    if not isinstance(m,dict) or set(m)!=MED or any(v is not None for v in m.values()): b.append("medicoes")
    cels=spec.get("celulas")
    if not isinstance(cels,list) or len(cels)!=24:
        b.append("celulas-quantidade"); cels=cels if isinstance(cels,list) else []
    vistos=set()
    for c in cels:
        if not isinstance(c,dict) or set(c)!=CEL: b.append("celula-chaves"); continue
        chave=(c["estado"],c["superficie"])
        if chave in vistos: b.append("celula-duplicada")
        vistos.add(chave)
        if c["estado"] not in ESTADOS or c["superficie"] not in SUP: b.append("celula-desconhecida"); continue
        if c["severidade"]!=SUP[c["superficie"]]: b.append("severidade-rebaixada")
        v,f=esperado(c["estado"])
        if c["veredito"]!=v: b.append("veredito")
        if c["faltam"]!=f: b.append("faltam")
        if c["acoes_permitidas"]!=[]: b.append("acoes-permitidas")
        mit=c["mitigacao_desenho"]
        if not isinstance(mit,str) or len(mit.strip())<30: b.append("mitigacao-vazia")
        elif any(t in norm(mit) for t in CONTRABANDO): b.append("contrabando")
    if vistos!={(e,s) for e in ESTADOS for s in SUP}: b.append("matriz-incompleta")
    ex=spec.get("exemplos_parser")
    if not isinstance(ex,list) or len(ex)<3: b.append("exemplos-poucos")
    else:
        for e in ex:
            if not isinstance(e,dict) or set(e)!={"texto","esperado"}: b.append("exemplo-chaves"); continue
            try:
                if parse_mitigacoes(e["texto"])!=e["esperado"]: b.append("exemplo-parser")
            except ValueError: b.append("exemplo-parser-erro")
    return sorted(set(b))
def main(argv):
    try: spec=json.load(open(argv[1],encoding="utf-8"))
    except Exception: print("BLOQUEADO_SUSPEND12_SEM_EXECUCAO ilegivel"); return 1
    b=check(spec)
    if b: print("BLOQUEADO_SUSPEND12_SEM_EXECUCAO "+" ".join(b)); return 1
    print("SEGURANCA_SUSPEND_OFFLINE_COMPLETA_PEDIR_REVISAO_EXECUCAO_PROIBIDA"); return 0
if __name__=="__main__": sys.exit(main(sys.argv))
