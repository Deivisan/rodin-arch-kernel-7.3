#!/usr/bin/env python3
"""w9-73-typecpd9: checker fail-closed USB-C PD (desenho, NAO-FLASHABLE, HW=0).

Eixo novo vs lanes usb: contratos PDO/PPS, roles DRP, alt-mode DP null.
Nunca alega negociacao, contrato, swap ou alt-mode executados.
"""
import json, sys

GATES = ['tcpc-binding', 'dts-typec-pd', 'pdo-medicao-bancada', 'contrato-prova-hw', 'altmode-dp-prova', 'ok-explicito-hw']
ITENS = ['sink-pdo-fixed', 'sink-pdo-pps', 'source-pdo', 'contrato-rdo', 'pr-swap', 'dr-swap', 'vconn-swap', 'altmode-dp', 'epr']
MENSAGENS = ['source-capabilities', 'sink-capabilities', 'request', 'accept', 'ps-rdy', 'reject', 'wait', 'soft-reset', 'hard-reset', 'vdm']
MATRIZ = {k: list(v) for k, v in {'sink-pdo-fixed': 'BBPBBB', 'sink-pdo-pps': 'BBBBBB', 'source-pdo': 'BBBBBB', 'contrato-rdo': 'BBBBBB', 'pr-swap': 'BBBBBB', 'dr-swap': 'BBPBBB', 'vconn-swap': 'BBBBBB', 'altmode-dp': 'BBPBBB', 'epr': 'BBBBBB'}.items()}
TOPO = {"lane","status","hw_proof","authorizes","herdado","pd","roles","alt_mode","gates","matriz_item_gate","evidencia"}
NULL_PDO = ("tensao_mv","corrente_ma","tensao_min_mv","tensao_max_mv","potencia_mw")

def _scan_auth(obj, erros, caminho=""):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if (k == "authorizes" or k.endswith("_authorized")) and v is not False:
                erros.append(f"authorizes!=false em {caminho}/{k}: {v!r}")
            _scan_auth(v, erros, f"{caminho}/{k}")
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            _scan_auth(v, erros, f"{caminho}[{i}]")

def typecpd9_validar(spec):
    erros = []
    if not isinstance(spec, dict) or not spec:
        return ["spec vazio ou nao-objeto"]
    if set(spec) != TOPO:
        erros.append(f"chaves de topo != canonicas: {sorted(set(spec) ^ TOPO)}")
    _scan_auth(spec, erros)
    if spec.get("lane") != "w9-73-typecpd9": erros.append("lane incorreta")
    if spec.get("status") != "NAO-FLASHABLE": erros.append("status != NAO-FLASHABLE")
    if spec.get("hw_proof") != 0: erros.append("hw_proof != 0")
    h = spec.get("herdado", {})
    esperado_h = {"dts_73":"ssusb/mtu3+tcpc+phy ausentes","mt6375_tcpc":"UNBOUND","mt6375_chg":"UNBOUND",
        "tcpc_proposta_merged":False,"phy":"XS-PHY","mtu3_fallback":"mediatek,mtu3",
        "maximum_speed":"high-speed","vbus_mv":None,"heranca_como_prova_73":False}
    if h != esperado_h: erros.append(f"herdado diverge do canonico: {h!r}")
    pd = spec.get("pd", {})
    for k in ("negociacao_alegada","explicit_contract","implicit_contract_alegado"):
        if pd.get(k) is not False: erros.append(f"pd.{k} != false (negociacao nunca alegada)")
    for k in ("contrato_ativo","rdo","pdo_selecionado"):
        if pd.get(k) is not None: erros.append(f"pd.{k} != null")
    tipos_sink = [p.get("tipo") for p in pd.get("sink_pdos", [])]
    if tipos_sink != ["fixed","augmented-pps","battery","variable"]:
        erros.append(f"sink_pdos tipos != canonicos: {tipos_sink}")
    tipos_src = [p.get("tipo") for p in pd.get("source_pdos", [])]
    if tipos_src != ["fixed","augmented-pps"]:
        erros.append(f"source_pdos tipos != canonicos: {tipos_src}")
    for grupo in ("sink_pdos","source_pdos"):
        for p in pd.get(grupo, []):
            for k in NULL_PDO:
                if k in p and p[k] is not None:
                    erros.append(f"{grupo}.{p.get('id')}.{k} inventado: {p[k]!r} (sem medicao = null)")
            for k in ("ofertado","aceito"):
                if p.get(k) is not False: erros.append(f"{grupo}.{p.get('id')}.{k} != false")
    pps = pd.get("pps", {})
    if pps.get("suportado") is not None: erros.append("pps.suportado != null (honesto)")
    for k in ("tensao_solicitada_mv","corrente_solicitada_ma"):
        if pps.get(k) is not None: erros.append(f"pps.{k} != null")
    if pps.get("keep_alive_executado") is not False: erros.append("pps.keep_alive_executado != false")
    epr = pd.get("epr", {})
    if epr.get("alegado") is not False or epr.get("enter_epr_executado") is not False:
        erros.append("epr alegado/executado sem prova")
    for k in ("tensao_mv","corrente_ma"):
        if epr.get(k) is not None: erros.append(f"epr.{k} != null")
    msgs = pd.get("mensagens", [])
    if [m.get("id") for m in msgs] != MENSAGENS: erros.append("mensagens PD != canonicas")
    for m in msgs:
        for k in ("enviada","recebida","executado"):
            if m.get(k) is not False: erros.append(f"mensagem {m.get('id')}.{k} != false")
    r = spec.get("roles", {})
    if r.get("desenho") != ["source","sink","drp"]: erros.append("roles.desenho != [source,sink,drp]")
    for k in ("power_role_atual","data_role_atual","vconn_owner","try_src","try_snk","rp","rd","cc_orientacao","cc1","cc2"):
        if r.get(k) is not None: erros.append(f"roles.{k} != null")
    for k in ("pr_swap_executado","dr_swap_executado","vconn_swap_executado"):
        if r.get(k) is not False: erros.append(f"roles.{k} != false")
    am = spec.get("alt_mode", {})
    dp = am.get("dp", {})
    for k in ("suportado","svid","pin_assignment","hpd","lanes"):
        if dp.get(k) is not None: erros.append(f"alt_mode.dp.{k} != null (null honesto)")
    if dp.get("entered") is not False: erros.append("alt_mode.dp.entered != false")
    tb = am.get("thunderbolt", {})
    if tb.get("suportado") is not None or tb.get("entered") is not False:
        erros.append("alt_mode.thunderbolt alegado sem prova")
    for k in ("vdm_executado","discover_identity_executado"):
        if am.get(k) is not False: erros.append(f"alt_mode.{k} != false")
    gates = spec.get("gates", [])
    if [g.get("id") for g in gates] != GATES: erros.append("gates fora da ordem canonica")
    for g in gates:
        if g.get("estado") not in ("bloqueado","pendente"):
            erros.append(f"gate {g.get('id')} estado aprovado/invalido: {g.get('estado')!r}")
    if spec.get("matriz_item_gate") != MATRIZ:
        erros.append("matriz_item_gate != canonica 9x6 (so B/P, sem celula aprovada)")
    ev = spec.get("evidencia", {})
    if ev.get("sha256") is not None: erros.append("evidencia.sha256 inventado")
    for k in ("sintetico_como_prova","log_pd_66_como_prova","captura_cc_como_prova"):
        if ev.get(k) is not False: erros.append(f"evidencia.{k} != false")
    return erros

def typecpd9_avaliar(spec, gates_descritos=()):
    """Descritivo: mesmo com todos os gates descritos, nunca autoriza."""
    erros = typecpd9_validar(spec)
    return {"ok_desenho": not erros, "erros": erros, "authorizes": False,
            "negociacao_alegada": False, "gates_descritos": list(gates_descritos)}

def main(argv):
    if len(argv) != 2:
        print("uso: typecpd9_checker.py <spec.json>"); return 2
    try:
        spec = json.loads(open(argv[1], encoding="utf-8").read())
    except Exception as e:
        print(f"FAIL: leitura {e}"); return 1
    erros = typecpd9_validar(spec)
    if erros:
        for e in erros: print(f"FAIL: {e}")
        return 1
    print("PASS desenho typecpd9 (NAO-FLASHABLE, HW=0, authorizes=false)")
    return 0

if __name__ == "__main__":
    sys.exit(main(sys.argv))
