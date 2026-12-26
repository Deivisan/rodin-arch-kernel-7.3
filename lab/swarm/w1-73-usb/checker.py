#!/usr/bin/env python3
"""Checker fail-closed w1-73-usb: mapa USB 7.3 (NAO-FLASHABLE, HW0).

Somente desenho: nunca autoriza PHY/controller/TCPC/gadget/host/VBUS,
flash, reboot, UFS ou DL0. Qualquer *authorizes/*_authorized != False,
celula/gate aprovado, SuperSpeed, TPHY no lugar de XS-PHY, TCPC proposta
tratada como merged, vusb33 confundido com VBUS, dono de VBUS antes do
gate, heranca 6.6/sintetico como prova ou ordem quebrada => FAIL.
avaliar_funcao e descritivo: authorizes=False sempre.
"""
import json, sys
from pathlib import Path

FUNCOES = ["phy-xs", "ssusb-mtu3", "tcpc-role",
           "gadget-ecm", "gadget-acm", "host-otg"]
GATES = ["dts-73-usb", "binding-verificado", "clocks-resets-supplies",
         "tcpc-proposta-vs-merged", "vbus-dono-unico",
         "velocidade-high-speed", "ok-explicito-hw"]
PRECEDENCIA = [("phy-xs", "ssusb-mtu3"), ("phy-xs", "tcpc-role"),
               ("ssusb-mtu3", "gadget-ecm"), ("ssusb-mtu3", "gadget-acm"),
               ("tcpc-role", "gadget-ecm"), ("tcpc-role", "host-otg"),
               ("gadget-ecm", "host-otg"), ("gadget-acm", "host-otg")]
ESTADOS_CELULA = {"B", "P"}
ESTADOS_GATE = {"bloqueado", "pendente"}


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
    if spec.get("lane") != "w1-73-usb" or spec.get("kernel") != "7.3":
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
    if ident.get("config_aplicada") is not False:
        e.append("config aplicada")

    energia = spec.get("energia", {})
    if energia.get("vbus_dono") != "nenhum-ate-gate" or energia.get("vbus_dono_unico") is not True:
        e.append("VBUS com dono antes do gate ou dono nao-unico")
    if energia.get("vusb33_e_vbus") is not False:
        e.append("vusb33 (MT6368) confundido com VBUS OTG (MT6375)")
    if energia.get("vbus_mv") is not None:
        e.append("vbus_mv inventado (esperado null/TBD)")

    ordem = spec.get("ordem_ativacao", [])
    if sorted(ordem) != sorted(FUNCOES) or len(ordem) != len(FUNCOES):
        e.append("ordem_ativacao nao e permutacao das funcoes")
    else:
        pos = {f: i for i, f in enumerate(ordem)}
        for a, b in PRECEDENCIA:
            if pos[a] >= pos[b]:
                e.append(f"precedencia quebrada: {a} !< {b}")
        if spec.get("ordem_teardown") != list(reversed(ordem)):
            e.append("teardown nao e inversa exata")

    funcs = spec.get("funcoes", [])
    if [f.get("id") for f in funcs] != FUNCOES:
        e.append("funcoes divergentes/fora de ordem")
    for f in funcs:
        if f.get("estado") != "somente-desenho" or f.get("bound") is not False \
                or f.get("escritas_executadas") is not False \
                or f.get("sourceia_vbus") is not False:
            e.append(f"funcao {f.get('id')} nao e somente-desenho inerte")

    gates = spec.get("gates", [])
    if [g.get("id") for g in gates] != GATES:
        e.append("gates divergentes/fora de ordem")
    for g in gates:
        if g.get("estado") not in ESTADOS_GATE:
            e.append(f"gate {g.get('id')} estado proibido: {g.get('estado')}")

    matriz = spec.get("matriz_funcao_gate", {})
    if sorted(matriz) != sorted(FUNCOES):
        e.append("matriz: linhas divergentes")
    for f in FUNCOES:
        linha = matriz.get(f, {})
        if sorted(linha) != sorted(GATES):
            e.append(f"matriz[{f}]: colunas incompletas/duplicadas")
            continue
        for g in GATES:
            if linha[g].get("estado") not in ESTADOS_CELULA:
                e.append(f"celula {f}x{g} aprovada/proibida")

    ev = spec.get("evidencia", {})
    if ev.get("sintetica_como_prova") is not False or ev.get("enumeracao_alegada") is not False:
        e.append("evidencia sintetica/enumeracao alegada")
    return e


def avaliar_funcao(spec, funcao, gates_descritos=()):
    """Descritivo apenas. Mesmo com todos os gates descritos: authorizes=False."""
    if funcao not in FUNCOES:
        return {"funcao": funcao, "estado": "desconhecida", "authorizes": False}
    linha = spec.get("matriz_funcao_gate", {}).get(funcao, {})
    bloqueios = [g for g in GATES if linha.get(g, {}).get("estado") == "B"]
    pendentes = [g for g in GATES if g not in gates_descritos]
    return {"funcao": funcao, "estado": "somente-desenho",
            "bloqueios": bloqueios, "pendentes": pendentes,
            "authorizes": False, "bind_authorized": False,
            "vbus_authorized": False, "flash_authorized": False}


def main(argv):
    alvo = Path(argv[1]) if len(argv) > 1 else Path(__file__).with_name("spec.json")
    spec = json.loads(alvo.read_text(encoding="utf-8"))
    erros = validar(spec)
    if erros:
        print(f"FAIL {alvo.name}: " + "; ".join(erros))
        return 1
    print(f"PASS {alvo.name}: desenho USB 7.3 fail-closed, authorizes=false")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
