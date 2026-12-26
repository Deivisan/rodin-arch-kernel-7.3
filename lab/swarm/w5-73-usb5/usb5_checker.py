#!/usr/bin/env python3
"""Checker fail-closed w5-73-usb5: descritores gadget USB 7.3.

NAO-FLASHABLE, HW0, somente desenho. Eixo novo vs w1 (mapa
funcao x gate), w3 (maquina de estados DRD) e w4 (ordem de
bring-up/teardown/rollback): aqui a identidade descritiva do gadget
ECM xor ACM -- device/config/IAD/interfaces/endpoints logicos/strings.
Nao habilita XS-PHY, ssusb/mtu3, TCPC, configfs, bind de UDC,
enumeracao, host/OTG nem VBUS; nao prova enumeracao no 7.3.
VID/PID/serial/endereco de endpoint/bInterval/bMaxPower reais sao
null/TBD: numero inventado = FAIL. Qualquer *authorizes/*_authorized
!= False, ECM+ACM simultaneos, SuperSpeed, celula/gate aprovado,
sintetico/heranca como prova => FAIL. usb5_avaliar_descritor e
descritivo: mesmo com todos os gates descritos, authorizes=False.
"""
import copy
import json
import sys
from pathlib import Path

ELEMENTOS = ["device", "config", "iad", "ecm-control", "ecm-data",
             "acm-control", "acm-data", "endpoints-logicos", "strings"]
GATES = ["vid-pid-atribuido", "binding-udc-mtu3", "configfs-aplicado",
         "enumeracao-host-prova", "strings-serial-privacidade",
         "ok-explicito-hw"]

# Tetos de desenho USB 2.0 high-speed (constantes da especificacao,
# nao medicao de HW): bulk HS <= 512 B, notificacao CDC interrupt
# desenhada <= 64 B, EP0 HS = 64 B. Valor real segue null ate prova.
TETO_BULK_HS = 512
TETO_INTERRUPT_NOTIFICACAO = 64
EP0_HS = 64

DEVICE = {
    "bcd_usb": "2.00-desenho", "bdevice_class": "ef", "bdevice_subclass": "02",
    "bdevice_protocol": "01", "classe_motivo": "misc-iad-desenho",
    "bmax_packet_size0": EP0_HS, "id_vendor": None, "id_product": None,
    "bcd_device": None, "imanufacturer": None, "iproduct": None,
    "iserial_number": None, "bnum_configurations": 1,
    "estado": "somente-desenho", "authorizes": False,
}
CONFIG = {
    "bconfiguration_value": 1, "bnum_interfaces_por_composicao": 2,
    "iconfiguration": None, "remote_wakeup": False,
    "self_powered": None, "bus_powered_alegado": False,
    "bmax_power_ma": None, "estado": "somente-desenho",
    "authorizes": False,
}
STRINGS = {
    "manufacturer": None, "product": None, "serial_number": None,
    "serial_derivado_de_hw": False, "serial_derivado_de_identificador": False,
    "langids": [], "estado": "tbd-sem-inventar", "authorizes": False,
}
COMPRIMENTOS = {  # bLength canonicos da especificacao USB/CDC
    "device": 18, "config": 9, "iad": 8, "interface": 9,
    "endpoint": 7, "cdc_functional_header": 5,
}
RESTRICOES = {
    "composicao": "ecm-xor-acm", "funcoes_simultaneas": False,
    "funcoes_por_config": 1, "isochronous": False,
    "control_alem_ep0": False, "endereco_endpoint_fixo": False,
    "alocacao_endpoint": "auto-tbd-udc", "maximum_speed": "high-speed",
    "superspeed": False, "remote_wakeup": False,
    "set_interface_executado": False, "config_aplicada": False,
}


def _ep(papel, interface, alt, direcao, transferencia, teto):
    return {"papel": papel, "interface": interface, "altsetting": alt,
            "direcao": direcao, "transferencia": transferencia,
            "endereco": None, "alocacao": "auto-tbd-udc",
            "teto_wmaxpacket_hs": teto, "wmaxpacket_real": None,
            "binterval": None, "estado": "somente-desenho",
            "authorizes": False}


def _iface(numero, alt, funcao, papel, classe, sub, proto, endpoints):
    return {"numero": numero, "altsetting": alt, "funcao": funcao,
            "papel": papel, "classe": classe, "subclasse": sub,
            "protocolo": proto, "endpoints": endpoints,
            "estado": "somente-desenho", "authorizes": False}


COMPOSICOES = [
    {"id": "gadget-ecm", "funcoes": ["ecm"], "exclusiva": True,
     "iad": {"bfunction_class": "02", "bfunction_subclass": "06",
             "bfunction_protocol": "00", "bfirst_interface": 0,
             "binterface_count": 2, "ifunction": None,
             "estado": "somente-desenho", "authorizes": False},
     "interfaces": [
         _iface(0, 0, "ecm", "control", "02", "06", "00",
                ["ecm-notificacao"]),
         # ECM data: alt0 ocioso sem endpoints, alt1 com par bulk.
         _iface(1, 0, "ecm", "data", "0a", "00", "00", []),
         _iface(1, 1, "ecm", "data", "0a", "00", "00",
                ["ecm-bulk-out", "ecm-bulk-in"])],
     "endpoints": [
         _ep("ecm-notificacao", 0, 0, "in", "interrupt",
             TETO_INTERRUPT_NOTIFICACAO),
         _ep("ecm-bulk-out", 1, 1, "out", "bulk", TETO_BULK_HS),
         _ep("ecm-bulk-in", 1, 1, "in", "bulk", TETO_BULK_HS)],
     "estado": "somente-desenho", "authorizes": False},
    {"id": "gadget-acm", "funcoes": ["acm"], "exclusiva": True,
     "iad": {"bfunction_class": "02", "bfunction_subclass": "02",
             "bfunction_protocol": "01", "bfirst_interface": 0,
             "binterface_count": 2, "ifunction": None,
             "estado": "somente-desenho", "authorizes": False},
     "interfaces": [
         _iface(0, 0, "acm", "control", "02", "02", "01",
                ["acm-notificacao"]),
         _iface(1, 0, "acm", "data", "0a", "00", "00",
                ["acm-bulk-out", "acm-bulk-in"])],
     "endpoints": [
         _ep("acm-notificacao", 0, 0, "in", "interrupt",
             TETO_INTERRUPT_NOTIFICACAO),
         _ep("acm-bulk-out", 1, 0, "out", "bulk", TETO_BULK_HS),
         _ep("acm-bulk-in", 1, 0, "in", "bulk", TETO_BULK_HS)],
     "estado": "somente-desenho", "authorizes": False},
]

CHAVES_TOPO = {"lane", "kernel", "nao_flashable", "hw", "authorizes",
               "flash_authorized", "bind_authorized",
               "configfs_authorized", "enumeracao_authorized",
               "escrita_rodin_authorized", "realidade_herdada",
               "identidade_desenho", "device_descriptor",
               "config_descriptor", "composicoes",
               "comprimentos_canonicos", "strings",
               "restricoes_endpoints", "gates", "matriz_descritor_gate",
               "evidencia", "fora_de_escopo"}


def _varrer_authorizes(obj, caminho="$"):
    erros = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            if (k.endswith("authorizes") or k.endswith("_authorized")) \
                    and v is not False:
                erros.append(f"{caminho}.{k} != false")
            erros += _varrer_authorizes(v, f"{caminho}.{k}")
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            erros += _varrer_authorizes(v, f"{caminho}[{i}]")
    return erros


def _int_exato(v):
    return isinstance(v, int) and not isinstance(v, bool)


def usb5_validar_endpoints(endpoints):
    """Regras semanticas de endpoints logicos (fail-closed)."""
    e = []
    if not isinstance(endpoints, list) or not endpoints:
        return ["endpoints vazio/ausente"]
    papeis = []
    for ep in endpoints:
        if not isinstance(ep, dict):
            e.append("endpoint nao-objeto")
            continue
        papel = ep.get("papel")
        if not isinstance(papel, str) or not papel:
            e.append("endpoint sem papel")
        papeis.append(papel)
        if ep.get("transferencia") not in ("bulk", "interrupt"):
            e.append(f"{papel}: transferencia proibida "
                     f"(isochronous/control alem do EP0)")
        if ep.get("direcao") not in ("in", "out"):
            e.append(f"{papel}: direcao invalida")
        if ep.get("transferencia") == "interrupt" \
                and ep.get("direcao") != "in":
            e.append(f"{papel}: notificacao CDC interrupt deve ser IN")
        teto = ep.get("teto_wmaxpacket_hs")
        if not _int_exato(teto) or teto <= 0:
            e.append(f"{papel}: teto wMaxPacketSize nao-inteiro/negativo")
        elif ep.get("transferencia") == "bulk" and teto > TETO_BULK_HS:
            e.append(f"{papel}: bulk HS acima de 512 (SuperSpeed?)")
        elif ep.get("transferencia") == "interrupt" \
                and teto > TETO_INTERRUPT_NOTIFICACAO:
            e.append(f"{papel}: interrupt notificacao acima do teto 64")
        if ep.get("endereco") is not None:
            e.append(f"{papel}: endereco fixo inventado (alocacao e do UDC)")
        if ep.get("wmaxpacket_real") is not None \
                or ep.get("binterval") is not None:
            e.append(f"{papel}: wMaxPacketSize/bInterval reais inventados")
        if ep.get("estado") != "somente-desenho":
            e.append(f"{papel}: endpoint nao-desenho")
    if len(papeis) != len(set(papeis)):
        e.append("papel de endpoint duplicado")
    # Par bulk IN+OUT obrigatorio em cada composicao CDC desenhada.
    bulk = {(x.get("direcao")) for x in endpoints
            if isinstance(x, dict) and x.get("transferencia") == "bulk"}
    if bulk != {"in", "out"}:
        e.append("par bulk IN/OUT ausente ou incompleto")
    return e


def usb5_composicao(nome):
    """Copia canonica da composicao (descritivo, authorizes=False)."""
    for c in COMPOSICOES:
        if c["id"] == nome:
            return copy.deepcopy(c)
    return {"id": nome, "estado": "desconhecida", "authorizes": False}


def usb5_avaliar_descritor(elemento, gates_descritos):
    """Descritivo: nunca autoriza, mesmo com todos os gates descritos."""
    if elemento not in ELEMENTOS or not isinstance(gates_descritos, list) \
            or any(g not in GATES for g in gates_descritos):
        return {"elemento": elemento, "estado": "invalido",
                "authorizes": False, "bind_authorized": False}
    return {"elemento": elemento, "estado": "somente-desenho",
            "gates_descritos": list(gates_descritos),
            "authorizes": False, "bind_authorized": False,
            "enumeracao_authorized": False}


def validar(spec):
    e = []
    if not isinstance(spec, dict) or set(spec) != CHAVES_TOPO:
        e.append("chaves de topo divergentes (fail-closed)")
        if not isinstance(spec, dict):
            return e
    if spec.get("lane") != "w5-73-usb5" or spec.get("kernel") != "7.3":
        e.append("lane/kernel divergente")
    if spec.get("nao_flashable") is not True or spec.get("hw") != "HW0":
        e.append("nao_flashable/HW0 ausente")
    e += _varrer_authorizes(spec)

    her = spec.get("realidade_herdada", {})
    if not isinstance(her, dict):
        her = {}
    if her.get("mt6375_chg") != "UNBOUND" or her.get("mt6375_tcpc") != "UNBOUND":
        e.append("chg/tcpc herdado nao-UNBOUND")
    if her.get("dts73_ssusb_mtu3_tcpc_phy_presentes") is not False:
        e.append("DTS 7.3 usb alegado presente sem prova")
    if her.get("heranca_como_prova_73") is not False:
        e.append("heranca 6.6 usada como prova 7.3")

    ident = spec.get("identidade_desenho", {})
    if not isinstance(ident, dict):
        ident = {}
    if ident.get("phy_tipo") != "xs-phy" or ident.get("phy_tphy") is not False:
        e.append("PHY nao e XS-PHY (TPHY proibido)")
    if ident.get("mtu3_compatible") != "mediatek,mtu3":
        e.append("mtu3 fora do fallback mediatek,mtu3 verificado")
    if ident.get("tcpc_merged") is not False \
            or ident.get("tcpc_estado") != "proposta":
        e.append("TCPC proposta tratada como merged")
    if ident.get("maximum_speed") != "high-speed" \
            or ident.get("superspeed") is not False:
        e.append("velocidade nao e high-speed / SuperSpeed alegado")
    if ident.get("vbus_dono") != "nenhum-ate-gate" \
            or ident.get("vusb33_e_vbus") is not False \
            or ident.get("vbus_mv") is not None:
        e.append("VBUS com dono/vusb33 confundido/vbus_mv inventado")

    dev = spec.get("device_descriptor", {})
    if isinstance(dev, dict):
        if dev.get("id_vendor") is not None or dev.get("id_product") is not None:
            e.append("VID/PID inventados (sem atribuicao, esperado null)")
        if dev.get("iserial_number") is not None:
            e.append("iSerialNumber inventado")
        if dev.get("bcd_usb") != "2.00-desenho":
            e.append("bcdUSB fora de 2.00-desenho (SuperSpeed proibido)")
        if not _int_exato(dev.get("bmax_packet_size0")) \
                or dev.get("bmax_packet_size0") != EP0_HS:
            e.append("bMaxPacketSize0 HS divergente de 64")
    if dev != DEVICE:
        e.append("device descriptor divergente do canonico desenho")

    cfg = spec.get("config_descriptor", {})
    if isinstance(cfg, dict):
        if cfg.get("bmax_power_ma") is not None:
            e.append("bMaxPower inventado (esperado null/TBD)")
        if cfg.get("remote_wakeup") is not False:
            e.append("remote-wakeup alegado sem prova")
        if cfg.get("self_powered") is not None \
                or cfg.get("bus_powered_alegado") is not False:
            e.append("alimentacao do config alegada sem prova")
    if cfg != CONFIG:
        e.append("config descriptor divergente do canonico desenho")

    if spec.get("strings") != STRINGS:
        e.append("strings divergentes (manufacturer/product/serial "
                 "inventados ou serial derivado de HW)")
    if spec.get("comprimentos_canonicos") != COMPRIMENTOS:
        e.append("bLength canonicos divergentes")
    if spec.get("restricoes_endpoints") != RESTRICOES:
        e.append("restricoes de endpoints/composicao divergentes")

    comps = spec.get("composicoes", [])
    if isinstance(comps, list):
        for c in comps:
            if isinstance(c, dict):
                if len(c.get("funcoes", [])) != 1:
                    e.append(f"{c.get('id')}: ECM+ACM simultaneos ou "
                             f"sem funcao (ecm-xor-acm)")
                e += usb5_validar_endpoints(c.get("endpoints"))
                numeros = sorted({i.get("numero") for i in
                                  c.get("interfaces", [])
                                  if isinstance(i, dict)})
                if numeros != [0, 1]:
                    e.append(f"{c.get('id')}: interfaces nao-contiguas "
                             f"a partir de 0")
                iad = c.get("iad", {})
                if not isinstance(iad, dict) \
                        or iad.get("bfirst_interface") != 0 \
                        or iad.get("binterface_count") != 2:
                    e.append(f"{c.get('id')}: IAD ausente/divergente")
    if comps != COMPOSICOES:
        e.append("composicoes divergentes do canonico ECM xor ACM")

    gates = spec.get("gates", [])
    if [g.get("id") for g in gates if isinstance(g, dict)] != GATES:
        e.append("gates divergentes/fora de ordem")
    for g in gates if isinstance(gates, list) else []:
        if not isinstance(g, dict) \
                or g.get("estado") not in ("pendente", "bloqueado"):
            e.append(f"gate {g.get('id') if isinstance(g, dict) else '?'} "
                     f"aprovado/desconhecido")

    matriz = spec.get("matriz_descritor_gate", {})
    if not isinstance(matriz, dict) or sorted(matriz) != sorted(ELEMENTOS):
        e.append("matriz descritor x gate incompleta")
    else:
        for el in ELEMENTOS:
            linha = matriz.get(el, {})
            if not isinstance(linha, dict) or sorted(linha) != sorted(GATES):
                e.append(f"matriz[{el}] incompleta")
                continue
            for gt in GATES:
                cel = linha[gt]
                if not isinstance(cel, dict) \
                        or cel.get("estado") not in ("B", "P") \
                        or cel.get("authorizes") is not False:
                    e.append(f"celula {el}x{gt} aprovada/invalida")

    ev = spec.get("evidencia", {})
    if not isinstance(ev, dict):
        ev = {}
    for chave in ("sintetico_como_prova", "dump_descritor_como_enumeracao",
                  "configfs_como_bind", "enumeracao_73_alegada",
                  "lsusb_66_como_prova_73"):
        if ev.get(chave) is not False:
            e.append(f"evidencia.{chave} != false")
    if ev.get("sha256") is not None:
        e.append("sha256 de evidencia inventado (esperado null)")

    fora = spec.get("fora_de_escopo", [])
    for item in ("flash", "reboot", "ufs", "dl0", "bind-udc",
                 "configfs-aplicado", "enumeracao-real", "vbus-source",
                 "superspeed", "vid-pid-inventado", "serial-de-hw"):
        if item not in fora:
            e.append(f"fora_de_escopo sem {item}")
    return e


def main(argv):
    caminho = Path(argv[1]) if len(argv) > 1 else \
        Path(__file__).with_name("spec.json")
    try:
        spec = json.loads(caminho.read_text(encoding="utf-8"))
    except Exception as exc:  # fail-closed: ilegivel = FAIL, rc != 0
        print(f"FAIL leitura: {exc}")
        return 1
    erros = validar(spec)
    if erros:
        for erro in erros:
            print(f"FAIL {erro}")
        return 1
    print("PASS desenho inerte w5-73-usb5 (authorizes=false)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
