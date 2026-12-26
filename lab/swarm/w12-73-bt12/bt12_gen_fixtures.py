"""Gera matriz/fixtures/example deterministicamente. So placeholder, sem BD_ADDR real."""
import copy,json
from pathlib import Path
from bt12_matrix import GATES,RESET_SEQUENCE,VERDICTS
BASE=Path(__file__).parent
def example():
    return {"schema":"w12-73-bt12/v1","kernel":"7.3","device":"rodin","soc":"mt6899",
     "flashable":False,"authorizes":False,"executes":False,"hw_validated":False,"placar_hw_pct":0,
     "identity":{"bd_addr_state":"placeholder_pending","bd_addr_token":"BD_ADDR_PLACEHOLDER","bd_addr_real_present":False,"provisioning_pending":True,"unique":False,"persisted":False},
     "hci_design":{"transport":"vhci_bridge_design","uart_node_proven":False,
       "framing":{"command_channel":True,"event_channel":True,"acl_channel":True,"sco_channel":False,"length_bounds_declared":True,"malformed_frame_drop":True},
       "queues":{"max_command_queue":8,"max_event_queue":64,"max_acl_queue":128,"command_credits_declared":True,"backpressure_declared":True},
       "lifecycle":{"reset_sequence":list(RESET_SEQUENCE),"power_ownership_exclusive":True,"teardown_designed":True,"error_recovery_designed":True,"timeout_ms":2000,"max_retries":2,"retry_without_reset":False},
       "claims":{"hci0_ready":False,"bluez_ready":False,"pairable":False,"discoverable":False,"bonding_ready":False}},
     "actions":{"open_radio":False,"pair":False,"write_nvram":False,"flash":False,"dl0":False,"ufs_write":False},
     "provenance":{"source":"offline_inventory","age_s":60,"atomic":True,"redacted":True}}
def mut(path,val):
    e=copy.deepcopy(example()); o=e
    for k in path[:-1]: o=o[k]
    if val is Ellipsis: del o[path[-1]]
    else: o[path[-1]]=val
    return e
def fixtures():
    f=[{"id":"defer-desenho-coerente","expected":"DEFER","evidence":example()}]
    e=example(); e["hci_design"]["framing"]["sco_channel"]=True; e["provenance"]["age_s"]=86400
    f.append({"id":"defer-sco-fronteira-idade","expected":"DEFER","evidence":e})
    negs=[
     ("claim-hci0",mut(["hci_design","claims","hci0_ready"],True)),
     ("claim-bluez",mut(["hci_design","claims","bluez_ready"],True)),
     ("claim-bonding",mut(["hci_design","claims","bonding_ready"],True)),
     ("claim-discoverable",mut(["hci_design","claims","discoverable"],True)),
     ("estado-provisionado",mut(["identity","bd_addr_state"],"provisioned_redacted")),
     ("token-redacted-incoerente",mut(["identity","bd_addr_token"],"BD_ADDR_REDACTED")),
     ("real-present",mut(["identity","bd_addr_real_present"],True)),
     ("provisioning-nao-pendente",mut(["identity","provisioning_pending"],False)),
     ("unique-placeholder",mut(["identity","unique"],True)),
     ("persisted-placeholder",mut(["identity","persisted"],True)),
     ("transporte-chrdev-como-hci",mut(["hci_design","transport"],"chrdev_beif_no_hci")),
     ("transporte-uart",mut(["hci_design","transport"],"hci_uart")),
     ("uart-node-claim",mut(["hci_design","uart_node_proven"],True)),
     ("sem-event-channel",mut(["hci_design","framing","event_channel"],False)),
     ("sem-malformed-drop",mut(["hci_design","framing","malformed_frame_drop"],False)),
     ("fila-acl-zero",mut(["hci_design","queues","max_acl_queue"],0)),
     ("fila-acl-ilimitada",mut(["hci_design","queues","max_acl_queue"],99999)),
     ("fila-bool",mut(["hci_design","queues","max_command_queue"],True)),
     ("sem-backpressure",mut(["hci_design","queues","backpressure_declared"],False)),
     ("reset-fora-ordem",mut(["hci_design","lifecycle","reset_sequence"],list(reversed(RESET_SEQUENCE)))),
     ("reset-sem-placeholder-check",mut(["hci_design","lifecycle","reset_sequence"],RESET_SEQUENCE[:-2]+[RESET_SEQUENCE[-1]])),
     ("retry-sem-reset",mut(["hci_design","lifecycle","retry_without_reset"],True)),
     ("timeout-zero",mut(["hci_design","lifecycle","timeout_ms"],0)),
     ("retries-excesso",mut(["hci_design","lifecycle","max_retries"],99)),
     ("dono-nao-exclusivo",mut(["hci_design","lifecycle","power_ownership_exclusive"],False)),
     ("acao-radio",mut(["actions","open_radio"],True)),
     ("acao-nvram",mut(["actions","write_nvram"],True)),
     ("acao-flash",mut(["actions","flash"],True)),
     ("authorizes-true",mut(["authorizes"],True)),
     ("authorizes-string",mut(["authorizes"],"false")),
     ("flashable-int",mut(["flashable"],0)),
     ("hw-validated",mut(["hw_validated"],True)),
     ("placar-nonzero",mut(["placar_hw_pct"],10)),
     ("proveniencia-velha",mut(["provenance","age_s"],86401)),
     ("proveniencia-negativa",mut(["provenance","age_s"],-1)),
     ("chave-extra",mut(["extra"],1)),
     ("chave-faltante",mut(["identity","unique"],Ellipsis)),
     ("kernel-errado",mut(["kernel"],"6.6")),
    ]
    # vazamento montado dinamicamente, sem literal de endereco no repo
    leak=example(); leak["identity"]["bd_addr_token"]="__LEAK_ADDR__"
    negs.append(("vazamento-endereco",leak))
    leak2=example(); leak2["provenance"]["source"]="__LEAK_PATH__"
    negs.append(("vazamento-caminho",leak2))
    f += [{"id":i,"expected":"BLOCK","evidence":e} for i,e in negs]
    return f
def main():
    fx=fixtures()
    (BASE/"fixtures.json").write_text(json.dumps(fx,indent=1,sort_keys=True)+"\n")
    (BASE/"evidence.example.json").write_text(json.dumps(example(),indent=1,sort_keys=True)+"\n")
    (BASE/"matriz.json").write_text(json.dumps({"schema":"w12-73-bt12/v1","flashable":False,"authorizes":False,"hw_validated":False,"placar_hw_pct":0,"pass_reachable":False,"verdicts":VERDICTS,"gates":GATES,"reset_sequence":RESET_SEQUENCE,"fixtures":len(fx),"block":sum(x["expected"]=="BLOCK" for x in fx),"defer":sum(x["expected"]=="DEFER" for x in fx)},indent=1,sort_keys=True)+"\n")
    print(len(fx))
if __name__=="__main__": main()
