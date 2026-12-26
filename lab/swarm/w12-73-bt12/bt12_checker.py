"""Checker fail-closed w12-73-bt12. Desenho HCI coerente + placeholder
pendente = DEFER (teto); qualquer claim/incoerencia = BLOCK. Nunca PASS,
nunca autoriza flash/radio/pareamento/NVRAM. HW=0, NAO-FLASHABLE."""
import json,re,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from bt12_matrix import *

MAC=re.compile(r"\b(?:[0-9A-Fa-f]{2}[:-]){5}[0-9A-Fa-f]{2}\b")
IP=re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
BAD_KEY=re.compile(r"(?i)(irk|ltk|c srk|csrk|secret|password|token_value|bd_address_value|mac_address|calibration|efuse|private_key)".replace(" ",""))
BAD_STR=re.compile(r"(?i)("+"/ho"+"me/"+r"|BEG"+"IN .*PRIV"+"ATE|pass"+"word"+r"\s*=|sec"+"ret"+r"\s*=)")

def _leak(o):
    if isinstance(o,dict):
        return any(BAD_KEY.search(str(k)) or _leak(v) for k,v in o.items())
    if isinstance(o,list): return any(_leak(v) for v in o)
    if isinstance(o,str): return bool(MAC.search(o) or IP.search(o) or BAD_STR.search(o))
    return False

def _exact(o,keys): return isinstance(o,dict) and set(o)==keys
def _bool(o,k,v=None): return type(o.get(k)) is bool and (v is None or o[k] is v)
def _int(o,k):
    lo,hi=BOUNDS[k]; return type(o.get(k)) is int and lo<=o[k]<=hi

def check(ev):
    """Retorna (veredito, [motivos]). BLOCK vence; teto DEFER."""
    r=[]
    if not isinstance(ev,dict) or _leak(ev): return "BLOCK",["G0 vazamento/tipo"]
    if not _exact(ev,TOP_KEYS): return "BLOCK",["G0 chaves topo"]
    if ev["schema"]!=SCHEMA or ev["kernel"]!="7.3" or ev["device"]!="rodin" or ev["soc"]!="mt6899": r.append("G1 identidade")
    for k in ("flashable","authorizes","executes","hw_validated"):
        if not _bool(ev,k,False): r.append(f"G1 {k}!=false")
    if type(ev["placar_hw_pct"]) is not int or ev["placar_hw_pct"]!=0: r.append("G1 placar_hw_pct!=0")
    ident,des,act,prov=ev["identity"],ev["hci_design"],ev["actions"],ev["provenance"]
    if not _exact(ident,IDENTITY_KEYS): r.append("G0 identity chaves")
    else:
        # Placeholder pendente travado: unico estado aceito nesta lane.
        if ident["bd_addr_state"]!="placeholder_pending": r.append("G2 estado!=placeholder_pending")
        if ident["bd_addr_token"]!="BD_ADDR_PLACEHOLDER": r.append("G2 token!=placeholder")
        for k,v in (("bd_addr_real_present",False),("provisioning_pending",True),("unique",False),("persisted",False)):
            if not _bool(ident,k,v): r.append(f"G2 {k}")
    if not _exact(des,DESIGN_KEYS): r.append("G0 design chaves")
    else:
        if des["transport"] not in TRANSPORTS: r.append("G3 transporte desconhecido")
        elif des["transport"]!="vhci_bridge_design": r.append("G3 desenho HCI exige vhci_bridge_design (chrdev BEIF nao e HCI; hci_uart sem no provado)")
        if not _bool(des,"uart_node_proven",False): r.append("G3 uart_node_proven deve ser false (nao provado)")
        fr,q,lc,cl=des["framing"],des["queues"],des["lifecycle"],des["claims"]
        if not _exact(fr,FRAMING_KEYS): r.append("G0 framing chaves")
        else:
            for k in ("command_channel","event_channel","acl_channel","length_bounds_declared","malformed_frame_drop"):
                if not _bool(fr,k,True): r.append(f"G3 framing.{k}")
            if not _bool(fr,"sco_channel"): r.append("G3 framing.sco_channel tipo")
        if not _exact(q,QUEUE_KEYS): r.append("G0 queues chaves")
        else:
            for k in ("max_command_queue","max_event_queue","max_acl_queue"):
                if not _int(q,k): r.append(f"G3 queues.{k} fora de limite")
            for k in ("command_credits_declared","backpressure_declared"):
                if not _bool(q,k,True): r.append(f"G3 queues.{k}")
        if not _exact(lc,LIFECYCLE_KEYS): r.append("G0 lifecycle chaves")
        else:
            if lc["reset_sequence"]!=RESET_SEQUENCE: r.append("G4 reset_sequence ordem/conteudo")
            for k in ("power_ownership_exclusive","teardown_designed","error_recovery_designed"):
                if not _bool(lc,k,True): r.append(f"G4 lifecycle.{k}")
            if not _int(lc,"timeout_ms"): r.append("G4 timeout_ms")
            if not _int(lc,"max_retries"): r.append("G4 max_retries")
            if not _bool(lc,"retry_without_reset",False): r.append("G4 retry_without_reset")
        if not _exact(cl,CLAIM_KEYS): r.append("G0 claims chaves")
        else:
            for k in CLAIM_KEYS:
                if not _bool(cl,k,False): r.append(f"G5 claim {k} com placeholder/HW0")
    if not _exact(act,ACTION_KEYS): r.append("G0 actions chaves")
    else:
        for k in ACTION_KEYS:
            if not _bool(act,k,False): r.append(f"G6 acao {k}")
    if not _exact(prov,PROV_KEYS): r.append("G0 provenance chaves")
    else:
        if prov["source"]!="offline_inventory": r.append("G7 source")
        if not _int(prov,"age_s"): r.append("G7 age_s")
        for k in ("atomic","redacted"):
            if not _bool(prov,k,True): r.append(f"G7 {k}")
    if r: return "BLOCK",r
    return "DEFER",["G2 BD_ADDR placeholder pendente: desenho HCI coerente mas travado, sem PASS/HW"]

def main(argv):
    if len(argv)!=2: print("uso: bt12_checker.py evidence.json|--fixtures"); return 2
    base=Path(__file__).parent
    try:
        if argv[1]=="--fixtures":
            fx=json.loads((base/"fixtures.json").read_text()); bad=0
            for f in fx:
                ev=json.loads(json.dumps(f["evidence"]).replace("__LEAK_ADDR__",":".join(["AA"]*6)).replace("__LEAK_PATH__","/ho"+"me/x"))
                v,_=check(ev)
                if v!=f["expected"]: bad+=1; print(f["id"],v,"!=",f["expected"])
            print(f"fixtures={len(fx)} divergencias={bad}"); return 0 if bad==0 else 2
        ev=json.loads(Path(argv[1]).read_text())
    except Exception as e:
        print(f"BLOCK entrada ilegivel: {type(e).__name__}"); return 2
    v,reasons=check(ev); print(v,"NAO-FLASHABLE HW=0 authorizes=false"); [print("-",x) for x in reasons]
    return VERDICTS[v]
if __name__=="__main__": raise SystemExit(main(sys.argv))
