#!/usr/bin/env python3
"""Checker fail-closed w3-73-usb3: maquina de estados DRD USB 7.3.

NAO-FLASHABLE, HW0, somente desenho. Nunca autoriza PHY/controller/
TCPC/gadget/host/VBUS/flash/reboot/UFS/DL0. Transicao direta
gadget<->host, source VBUS fora de host-otg (e mesmo nele bloqueado
ate gate), fault com retry automatico, suspenso trocando de papel,
SuperSpeed, TPHY, TCPC proposta como merged, celula/gate aprovado
ou qualquer *authorizes/*_authorized != False => FAIL.
avaliar_transicao e descritivo: authorizes=False sempre.
"""
import json, sys
from pathlib import Path

ESTADOS = ["detached", "gadget-ecm", "gadget-acm", "host-otg",
           "suspenso", "fault-latched"]
GATES = ["dts-73-usb", "tcpc-proposta-vs-merged", "vbus-dono-unico",
         "role-switch-binding", "suspend-wakeup", "ok-explicito-hw"]
VBUS_POR_ESTADO = {
    "detached": "nenhum",
    "gadget-ecm": "sink",
    "gadget-acm": "sink",
    "host-otg": "source-bloqueado-ate-gate",
    "suspenso": "mantem-papel-sem-novo-source",
    "fault-latched": "source-desligado-latched",
}
# (de, para, gatilho, condicao) — tabela canonica completa, sem extras.
TRANSICOES = [
    ("detached", "gadget-ecm", "tcpc-sink-attach", "papel-sink-registrado"),
    ("detached", "gadget-acm", "tcpc-sink-attach", "papel-sink-registrado"),
    ("detached", "host-otg", "tcpc-source-attach", "vbus-gate-pendente"),
    ("gadget-ecm", "detached", "disconnect", "teardown-inverso"),
    ("gadget-acm", "detached", "disconnect", "teardown-inverso"),
    ("host-otg", "detached", "disconnect", "source-off-antes-teardown"),
    ("gadget-ecm", "suspenso", "suspend", "papel-registrado"),
    ("gadget-acm", "suspenso", "suspend", "papel-registrado"),
    ("host-otg", "suspenso", "suspend", "papel-registrado"),
    ("suspenso", "gadget-ecm", "resume", "retoma-mesmo-papel-registrado"),
    ("suspenso", "gadget-acm", "resume", "retoma-mesmo-papel-registrado"),
    ("suspenso", "host-otg", "resume", "retoma-mesmo-papel-registrado"),
    ("suspenso", "detached", "disconnect", "teardown-inverso"),
    ("gadget-ecm", "fault-latched", "erro-enumeracao", "source-off-latch"),
    ("gadget-acm", "fault-latched", "erro-enumeracao", "source-off-latch"),
    ("host-otg", "fault-latched", "vbus-fault", "source-off-latch"),
    ("suspenso", "fault-latched", "erro-resume", "source-off-latch"),
    ("fault-latched", "detached", "reset-explicito", "gate-ok-explicito-hw"),
]
PROIBIDAS = [
    ("gadget-ecm", "host-otg"), ("gadget-acm", "host-otg"),
    ("host-otg", "gadget-ecm"), ("host-otg", "gadget-acm"),
    ("gadget-ecm", "gadget-acm"), ("gadget-acm", "gadget-ecm"),
    ("fault-latched", "gadget-ecm"), ("fault-latched", "gadget-acm"),
    ("fault-latched", "host-otg"), ("fault-latched", "suspenso"),
    ("detached", "suspenso"), ("detached", "fault-latched"),
]
CHAVES_TOPO = {"lane", "kernel", "nao_flashable", "hw", "authorizes",
               "flash_authorized", "bind_authorized", "vbus_authorized",
               "escrita_rodin_authorized", "realidade_herdada",
               "identidade_desenho", "energia", "estados", "transicoes",
               "transicoes_proibidas", "recuperacao", "gates",
               "matriz_estado_gate", "evidencia", "fora_de_escopo"}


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
    if spec.get("lane") != "w3-73-usb3" or spec.get("kernel") != "7.3":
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

    energia = spec.get("energia", {})
    if energia.get("vbus_dono") != "nenhum-ate-gate" or energia.get("vbus_dono_unico") is not True:
        e.append("VBUS com dono antes do gate ou dono nao-unico")
    if energia.get("vusb33_e_vbus") is not False:
        e.append("vusb33 (MT6368) confundido com VBUS OTG (MT6375)")
    if energia.get("vbus_mv") is not None:
        e.append("vbus_mv inventado (esperado null/TBD)")

    estados = spec.get("estados", [])
    if [s.get("id") for s in estados if isinstance(s, dict)] != ESTADOS:
        e.append("estados divergentes/fora de ordem")
    for s in estados:
        if not isinstance(s, dict):
            e.append("estado nao-objeto"); continue
        if s.get("estado") != "somente-desenho" or s.get("bound") is not False \
                or s.get("escritas_executadas") is not False:
            e.append(f"estado {s.get('id')} nao e somente-desenho inerte")
        if s.get("vbus_modo") != VBUS_POR_ESTADO.get(s.get("id")):
            e.append(f"estado {s.get('id')} vbus_modo proibido: {s.get('vbus_modo')}")

    trans = spec.get("transicoes", [])
    obtidas = [(t.get("de"), t.get("para"), t.get("gatilho"), t.get("condicao"))
               for t in trans if isinstance(t, dict)]
    if obtidas != TRANSICOES:
        e.append("transicoes divergentes da tabela canonica (ausente/extra/ordem)")
    for t in trans:
        if isinstance(t, dict) and t.get("executada") is not False:
            e.append(f"transicao {t.get('de')}->{t.get('para')} alegada executada")
    pares = {(a, b) for a, b, _, _ in obtidas}
    for a, b in PROIBIDAS:
        if (a, b) in pares:
            e.append(f"transicao proibida presente: {a}->{b}")
    proibidas = [(p.get("de"), p.get("para")) for p in spec.get("transicoes_proibidas", [])
                 if isinstance(p, dict)]
    if proibidas != PROIBIDAS:
        e.append("lista de proibidas divergente/incompleta")
    # Todo caminho gadget<->host passa por detached: sem aresta direta
    # (acima) e detached e o unico vizinho comum de entrada.
    entradas_host = {a for a, b in pares if b == "host-otg" and a != "suspenso"}
    if entradas_host != {"detached"}:
        e.append("host-otg alcancavel sem passar por detached")

    rec = spec.get("recuperacao", {})
    if rec.get("retry_automatico") is not False or rec.get("max_tentativas_automaticas") != 0:
        e.append("retry automatico de fault proibido (latch exige reset explicito)")
    if rec.get("backoff_ms") is not None:
        e.append("backoff inventado (esperado null/TBD)")
    if rec.get("fault_saida_unica") != "detached-via-reset-explicito":
        e.append("saida de fault-latched divergente")

    gates = spec.get("gates", [])
    if [g.get("id") for g in gates if isinstance(g, dict)] != GATES:
        e.append("gates divergentes/fora de ordem")
    for g in gates:
        if isinstance(g, dict) and g.get("estado") not in {"bloqueado", "pendente"}:
            e.append(f"gate {g.get('id')} estado proibido: {g.get('estado')}")

    matriz = spec.get("matriz_estado_gate", {})
    if sorted(matriz) != sorted(ESTADOS):
        e.append("matriz: linhas divergentes")
    for est in ESTADOS:
        linha = matriz.get(est, {})
        if sorted(linha) != sorted(GATES):
            e.append(f"matriz[{est}]: colunas incompletas/duplicadas")
            continue
        for g in GATES:
            if linha[g].get("estado") not in {"B", "P"}:
                e.append(f"celula {est}x{g} aprovada/proibida")

    ev = spec.get("evidencia", {})
    if ev.get("sintetica_como_prova") is not False or ev.get("enumeracao_alegada") is not False \
            or ev.get("role_switch_alegado") is not False:
        e.append("evidencia sintetica/enumeracao/role-switch alegada")
    return e


def avaliar_transicao(spec, de, para, gates_descritos=()):
    """Descritivo apenas. Mesmo transicao canonica + todos os gates:
    authorizes=False (desenho nao executa role-switch/VBUS)."""
    canonica = any(a == de and b == para for a, b, _, _ in TRANSICOES)
    proibida = (de, para) in PROIBIDAS
    return {"de": de, "para": para,
            "estado": "somente-desenho" if canonica else "proibida-ou-desconhecida",
            "canonica": canonica, "proibida": proibida,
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
    print(f"PASS {alvo.name}: DRD USB 7.3 fail-closed, authorizes=false")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
