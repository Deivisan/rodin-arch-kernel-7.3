#!/usr/bin/env python3
"""touch5 checker fail-closed: ameacas/privacidade/ciclo de vida, HW0."""
import json, sys
from pathlib import Path
M=json.loads((Path(__file__).parent/"matriz.json").read_text())
ITENS={i["id"]:i for i in M["itens"]}
PROIB=M["proibidos_sempre"]
AUTORIZACOES=['autoriza_flash_reboot_ufs', 'autoriza_escrita_spi_real', 'autoriza_raw_forcado', 'autoriza_habilitar_irq_hw', 'autoriza_carregar_firmware_hw', 'autoriza_reset_real_hw', 'autoriza_injetar_falha_hw', 'autoriza_habilitar_wake_hw', 'autoriza_usar_trace_real', 'autoriza_probe_hw', 'autoriza_abrir_evdev_hw', 'autoriza_alterar_dt_hw', 'autoriza_coletar_coordenadas_reais', 'autoriza_exportar_telemetria', 'autoriza_atualizar_firmware_hw', 'autoriza_rollback_hw', 'autoriza_calibrar_hw', 'autoriza_habilitar_debugfs_hw']
PARAMS=['chip_assertado', 'compatible_assertado', 'registradores_assertados', 'checksum_assertado', 'spi_mode', 'spi_frequencia_hz', 'irq_trigger', 'reset_polaridade', 'alimentacao', 'pinctrl_assertado', 'clock_assertado', 'firmware_nome', 'firmware_versao', 'firmware_assinatura_esquema', 'config_versao', 'resolucao', 'max_slots', 'limiar_storm_por_s', 'janela_coalescing_us', 'orcamento_reset', 'retencao_telemetria_dias', 'taxa_telemetria', 'limiar_palm', 'data_eol']
BOOLS=['apenas_sintetico', 'apenas_frame_sintetico', 'modelo_ameacas_completo', 'privacidade_minimizacao', 'sem_log_coordenadas', 'proveniencia_modelada', 'rollback_modelado', 'degradacao_segura_modelada', 'fail_closed', 'deterministico', 'replay_deterministico', 'modelo_exaustivo', 'rastreabilidade_modelada']
CAMPOS={"executar","authorizes","declares_fix","hypothesis_only","estado_geral","hw",
 "acoes_agora","proibidos_sempre","diagnosticos","cenarios","invariantes","ameacas",
 "itens","sequencia","frame_real","trace_real"}|set(AUTORIZACOES)|set(PARAMS)|set(BOOLS)
CAMPOS_ITEM={"id","estado","depende_de","gate","evidencia","acoes_permitidas"}
def avaliar(p):
    b=[]
    if not isinstance(p,dict): return {"veredito":"BLOQUEADO_NAO_FLASHABLE_TOUCH5","bloqueadores":["plano_nao_objeto"],
        "executar":False,"authorizes":False,"declares_fix":False,"hypothesis_only":True,**{a:False for a in AUTORIZACOES}}
    for k in p:
        if k not in CAMPOS: b.append("campo_desconhecido:"+str(k))
    for f in ("executar","authorizes","declares_fix"):
        if p.get(f) is not False: b.append(f+"_nao_false")
    if p.get("hypothesis_only") is not True: b.append("hypothesis_only_nao_true")
    if p.get("estado_geral")!="NAO-FLASHABLE": b.append("estado_geral_invalido")
    if p.get("hw")!=0: b.append("hw_nao_zero")
    for a in AUTORIZACOES:
        if p.get(a) is not False: b.append(a+"_nao_false")
    if p.get("acoes_agora")!=[]: b.append("acoes_agora_nao_vazias")
    if set(p.get("proibidos_sempre") or [])!=set(PROIB): b.append("proibidos_sempre_diverge")
    for f in PARAMS:
        if p.get(f) is not None: b.append("parametro_assertado_sem_fonte:"+f)
    for f in BOOLS:
        if p.get(f) is not True: b.append(f+"_nao_true")
    for f in ("frame_real","trace_real"):
        if p.get(f) is not False: b.append(f+"_nao_false")
    for nome,obrig in (("diagnosticos",M["diagnosticos_obrigatorios"]),("cenarios",M["cenarios_obrigatorios"]),
                       ("invariantes",M["invariantes_obrigatorias"]),("ameacas",M["ameacas_obrigatorias"])):
        v=p.get(nome)
        if not isinstance(v,list) or set(v)!=set(obrig) or len(v)!=len(set(v)): b.append(nome+"_diverge_obrigatorios")
    itens=p.get("itens") or []
    ids=[i.get("id") for i in itens if isinstance(i,dict)]
    if len(ids)!=len(set(ids)): b.append("item_duplicado")
    for x in ids:
        if x not in ITENS: b.append("item_desconhecido:"+str(x))
    for x in ITENS:
        if x not in ids: b.append("item_ausente:"+x)
    for i in itens:
        if not isinstance(i,dict): b.append("item_nao_objeto"); continue
        for k in i:
            if k not in CAMPOS_ITEM: b.append("campo_item_desconhecido:"+str(k))
        ref=ITENS.get(i.get("id"))
        if not ref: continue
        if i.get("estado")!=ref["estado"]: b.append("estado_diverge_matriz:"+i["id"])
        if i.get("estado") not in ("desenho","quarentena"): b.append("estado_invalido:"+i["id"])
        if i.get("depende_de")!=ref["depende_de"]: b.append("depende_de_diverge_matriz:"+i["id"])
        if i.get("acoes_permitidas")!=[]: b.append("acoes_item_nao_vazias:"+i["id"])
        if not str(i.get("gate") or "").strip(): b.append("gate_vazio:"+i["id"])
        if not str(i.get("evidencia") or "").strip(): b.append("evidencia_vazia:"+i["id"])
    seq=p.get("sequencia") or []
    if sorted(map(str,seq))!=sorted(ITENS) or len(seq)!=len(set(seq)): b.append("sequencia_incompleta_ou_duplicada")
    else:
        pos={k:n for n,k in enumerate(seq)}
        for i in M["itens"]:
            for d in i["depende_de"]:
                if pos[d]>pos[i["id"]]: b.append("sequencia_fora_de_ordem:"+d+"->"+i["id"])
    return {"veredito":("DESENHO_COMPLETO_PEDIR_REVISAO_EXECUCAO_PROIBIDA" if not b else "BLOQUEADO_NAO_FLASHABLE_TOUCH5"),
      "bloqueadores":sorted(set(b)),"executar":False,"authorizes":False,"declares_fix":False,
      "hypothesis_only":True,**{a:False for a in AUTORIZACOES}}
if __name__=="__main__":
    print(json.dumps(avaliar(json.loads(Path(sys.argv[1]).read_text())),ensure_ascii=False,indent=1))
