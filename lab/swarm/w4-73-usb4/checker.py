#!/usr/bin/env python3
"""Checker fail-closed w4-73-usb4: ordem bring-up/teardown USB 7.3.

NAO-FLASHABLE, HW0, somente desenho. Sequencia da w1 (mapa) e w3
(maquina DRD): aqui a ordem dos passos, divergencia gadget/host apos
prefixo comum, teardown = inverso exato, rollback de fault = inverso
do prefixo concluido, VBUS source ultimo no bring-up host e primeiro
a desligar no teardown. Nunca autoriza PHY/controller/TCPC/gadget/
UDC/host/VBUS/flash/reboot/UFS/DL0. Qualquer *authorizes/*_authorized
!= False, passo executado, timeout/corrente inventados, ECM+ACM ou
gadget+host simultaneos, celula/gate aprovado => FAIL.
avaliar_sequencia/rollback_prefixo sao descritivos: authorizes=False.
"""
import json, sys
from pathlib import Path

PASSOS = ["detached-inerte", "papel-registrado-tcpc", "phy-preparada",
          "controller-preparado", "gadget-composto", "udc-vinculado-desenho",
          "gadget-enumerado-desenho", "host-preparado-sem-vbus",
          "host-vbus-source-desenho", "fault-latched-rollback"]
GATES = ["dts-73-usb", "tcpc-proposta-vs-merged", "phy-xs-binding",
         "udc-gadget-binding", "vbus-dono-unico", "ok-explicito-hw"]
GADGET = PASSOS[:7]
HOST = PASSOS[:4] + PASSOS[7:9]
# id -> (trilha, precondicao, rollback, vbus_modo)
CANON = {
 "detached-inerte": ("comum", "nenhuma", "nenhum", "nenhum"),
 "papel-registrado-tcpc": ("comum", "detached-inerte", "desregistrar-papel", "nenhum"),
 "phy-preparada": ("comum", "papel-registrado-tcpc", "despreparar-phy", "nenhum"),
 "controller-preparado": ("comum", "phy-preparada", "despreparar-controller", "nenhum"),
 "gadget-composto": ("gadget", "controller-preparado", "descompor-gadget", "sink"),
 "udc-vinculado-desenho": ("gadget", "gadget-composto", "desvincular-udc", "sink"),
 "gadget-enumerado-desenho": ("gadget", "udc-vinculado-desenho", "encerrar-enumeracao", "sink"),
 "host-preparado-sem-vbus": ("host", "controller-preparado", "despreparar-host", "nenhum"),
 "host-vbus-source-desenho": ("host", "host-preparado-sem-vbus", "desligar-source-vbus", "source-bloqueado-ate-gate"),
 "fault-latched-rollback": ("fault", "qualquer-passo-executado-desenho", "reset-explicito-para-detached", "source-desligado-latched"),
}
CHAVES_TOPO = {"lane", "kernel", "nao_flashable", "hw", "authorizes",
               "flash_authorized", "bind_authorized", "vbus_authorized",
               "escrita_rodin_authorized", "realidade_herdada",
               "identidade_desenho", "energia", "passos",
               "ordem_bringup_gadget", "ordem_bringup_host",
               "ordem_teardown_gadget", "ordem_teardown_host", "divergencia",
               "rollback_fault", "gates", "matriz_passo_gate", "evidencia",
               "fora_de_escopo"}


def _varrer_authorizes(obj, caminho="$"):
    erros = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            if (k.endswith("authorizes") or k.endswith("_authorized")) and v is not False:
                erros.append(f"{caminho}.{k} != false")
            erros += _varrer_authorizes(v, f"{caminho}.{k}")
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            erros += _varrer_authorizes(v, f"{caminho}[{i}]")
    return erros


def validar(spec):
    e = []
    if not isinstance(spec, dict) or set(spec) != CHAVES_TOPO:
        e.append("chaves de topo divergentes (fail-closed)")
        if not isinstance(spec, dict):
            return e
    if spec.get("lane") != "w4-73-usb4" or spec.get("kernel") != "7.3":
        e.append("lane/kernel divergente")
    if spec.get("nao_flashable") is not True or spec.get("hw") != "HW0":
        e.append("nao_flashable/HW0 ausente")
    e += _varrer_authorizes(spec)

    her = spec.get("realidade_herdada", {})
    if her.get("mt6375_chg") != "UNBOUND" or her.get("mt6375_tcpc") != "UNBOUND":
        e.append("chg/tcpc herdado nao-UNBOUND")
    if her.get("dts73_ssusb_mtu3_tcpc_phy_presentes") is not False:
        e.append("DTS 7.3 usb alegado presente sem prova")
    if her.get("heranca_como_prova_73") is not False:
        e.append("heranca 6.6 usada como prova 7.3")

    ident = spec.get("identidade_desenho", {})
    if ident.get("phy_tipo") != "xs-phy" or ident.get("phy_tphy") is not False:
        e.append("PHY nao e XS-PHY (TPHY proibido)")
    if ident.get("mtu3_compatible") != "mediatek,mtu3":
        e.append("mtu3 fora do fallback mediatek,mtu3 verificado")
    if ident.get("tcpc_merged") is not False or ident.get("tcpc_estado") != "proposta":
        e.append("TCPC proposta tratada como merged")
    if ident.get("maximum_speed") != "high-speed" or ident.get("superspeed") is not False:
        e.append("velocidade nao e high-speed / SuperSpeed alegado")
    if ident.get("dr_mode") != "otg-desenho" or ident.get("config_aplicada") is not False:
        e.append("dr_mode/config divergente ou aplicada")
    if ident.get("remote_wakeup") is not False:
        e.append("remote-wakeup alegado sem prova")
    if ident.get("gadget_funcoes_simultaneas") is not False \
            or ident.get("gadget_composicao") != "ecm-xor-acm":
        e.append("ECM+ACM simultaneos (composicao e ecm-xor-acm)")

    energia = spec.get("energia", {})
    if energia.get("vbus_dono") != "nenhum-ate-gate" or energia.get("vbus_dono_unico") is not True:
        e.append("VBUS com dono antes do gate ou dono nao-unico")
    if energia.get("vusb33_e_vbus") is not False:
        e.append("vusb33 (MT6368) confundido com VBUS OTG (MT6375)")
    if energia.get("vbus_mv") is not None or energia.get("vbus_ma") is not None:
        e.append("vbus_mv/vbus_ma inventados (esperado null/TBD)")
    if energia.get("source_ultimo_no_bringup_host") is not True \
            or energia.get("source_primeiro_no_teardown_host") is not True:
        e.append("source VBUS fora das pontas da trilha host")

    passos = spec.get("passos", [])
    if [p.get("id") for p in passos if isinstance(p, dict)] != PASSOS:
        e.append("passos divergentes/fora de ordem")
    for p in passos:
        if not isinstance(p, dict):
            e.append("passo nao-objeto"); continue
        canon = CANON.get(p.get("id"))
        if canon and (p.get("trilha"), p.get("precondicao"),
                      p.get("rollback"), p.get("vbus_modo")) != canon:
            e.append(f"passo {p.get('id')} trilha/precondicao/rollback/vbus proibido")
        if p.get("estado") != "somente-desenho" or p.get("executado") is not False:
            e.append(f"passo {p.get('id')} alegado executado/nao-desenho")
        if p.get("timeout_ms") is not None:
            e.append(f"passo {p.get('id')} timeout inventado (esperado null/TBD)")
        if p.get("tentativas_automaticas") != 0:
            e.append(f"passo {p.get('id')} retry automatico proibido")

    # Ordens exatas: bring-up canonico, teardown = inverso exato.
    if spec.get("ordem_bringup_gadget") != GADGET:
        e.append("bring-up gadget divergente (papel<phy<controller<composto<udc<enumerado)")
    if spec.get("ordem_bringup_host") != HOST:
        e.append("bring-up host divergente (source VBUS e o ultimo passo)")
    if spec.get("ordem_teardown_gadget") != list(reversed(GADGET)):
        e.append("teardown gadget nao e o inverso exato do bring-up")
    if spec.get("ordem_teardown_host") != list(reversed(HOST)):
        e.append("teardown host nao e o inverso exato (source desliga primeiro)")
    # Precondicao de cada passo (fora detached/fault) e o passo anterior
    # na sua trilha: nenhuma aresta pula etapa.
    for ordem in (GADGET, HOST):
        for anterior, atual in zip(ordem, ordem[1:]):
            if CANON[atual][1] != anterior:
                e.append(f"precondicao quebrada: {anterior} -> {atual}")

    div = spec.get("divergencia", {})
    if div.get("prefixo_comum") != PASSOS[:4] or div.get("ponto") != "controller-preparado":
        e.append("divergencia gadget/host fora do prefixo comum")
    if div.get("gadget_e_host_simultaneos") is not False \
            or div.get("troca_de_trilha_sem_detached") is not False:
        e.append("gadget+host simultaneos ou troca de trilha sem detached")

    rb = spec.get("rollback_fault", {})
    if rb.get("regra") != "inverso-exato-do-prefixo-concluido":
        e.append("rollback de fault nao e o inverso do prefixo concluido")
    if rb.get("retry_automatico") is not False or rb.get("max_tentativas_automaticas") != 0:
        e.append("retry automatico de fault proibido (latch exige reset explicito)")
    if rb.get("backoff_ms") is not None:
        e.append("backoff inventado (esperado null/TBD)")
    if rb.get("saida_unica") != "detached-via-reset-explicito":
        e.append("saida de fault-latched divergente")

    gates = spec.get("gates", [])
    if [g.get("id") for g in gates if isinstance(g, dict)] != GATES:
        e.append("gates divergentes/fora de ordem")
    for g in gates:
        if isinstance(g, dict) and g.get("estado") not in {"bloqueado", "pendente"}:
            e.append(f"gate {g.get('id')} estado proibido: {g.get('estado')}")

    matriz = spec.get("matriz_passo_gate", {})
    if sorted(matriz) != sorted(PASSOS):
        e.append("matriz: linhas divergentes")
    for passo in PASSOS:
        linha = matriz.get(passo, {})
        if sorted(linha) != sorted(GATES):
            e.append(f"matriz[{passo}]: colunas incompletas/duplicadas")
            continue
        for g in GATES:
            if linha[g].get("estado") not in {"B", "P"}:
                e.append(f"celula {passo}x{g} aprovada/proibida")

    ev = spec.get("evidencia", {})
    if ev.get("sintetica_como_prova") is not False or ev.get("enumeracao_alegada") is not False \
            or ev.get("bind_alegado") is not False or ev.get("source_alegado") is not False:
        e.append("evidencia sintetica/enumeracao/bind/source alegados")
    return e


def rollback_prefixo(ordem, concluidos):
    """Descritivo: rollback de fault apos `concluidos` passos da trilha
    e o inverso exato desse prefixo (nada alem, nada a menos)."""
    if ordem not in (GADGET, HOST) or not 0 <= concluidos <= len(ordem):
        return {"passos_rollback": [], "estado": "proibida-ou-desconhecida",
                "authorizes": False, "bind_authorized": False,
                "vbus_authorized": False, "flash_authorized": False}
    return {"passos_rollback": list(reversed(ordem[:concluidos])),
            "estado": "somente-desenho", "authorizes": False,
            "bind_authorized": False, "vbus_authorized": False,
            "flash_authorized": False}


def avaliar_sequencia(spec, trilha, gates_descritos=()):
    """Descritivo apenas. Mesmo trilha canonica + todos os gates:
    authorizes=False (desenho nao executa bind/VBUS/enumeracao)."""
    ordem = {"gadget": GADGET, "host": HOST}.get(trilha)
    return {"trilha": trilha,
            "estado": "somente-desenho" if ordem else "proibida-ou-desconhecida",
            "ordem_bringup": list(ordem) if ordem else [],
            "ordem_teardown": list(reversed(ordem)) if ordem else [],
            "pendentes": [g for g in GATES if g not in gates_descritos],
            "authorizes": False, "bind_authorized": False,
            "vbus_authorized": False, "flash_authorized": False}


def main(argv):
    alvo = Path(argv[1]) if len(argv) > 1 else Path(__file__).with_name("spec.json")
    try:
        spec = json.loads(alvo.read_text(encoding="utf-8"))
    except Exception as exc:  # fail-closed em entrada ilegivel
        print(f"FAIL {alvo.name}: entrada ilegivel: {exc}")
        return 1
    erros = validar(spec)
    if erros:
        print(f"FAIL {alvo.name}: " + "; ".join(erros))
        return 1
    print(f"PASS {alvo.name}: ordem USB 7.3 fail-closed, authorizes=false")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
