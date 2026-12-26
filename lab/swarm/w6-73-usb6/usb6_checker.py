#!/usr/bin/env python3
"""Checker fail-closed w6-73-usb6: requisicoes de controle EP0/CDC 7.3.

NAO-FLASHABLE, HW0, somente desenho. Eixo novo vs w1 (mapa
funcao x gate), w3 (maquina de estados DRD), w4 (ordem de
bring-up/teardown/rollback) e w5 (descritores gadget): aqui o
tratamento desenhado do setup packet -- requisicoes standard USB e
de classe CDC ECM/ACM, politica de stall, tetos de wLength e valores
que seguem null/TBD (endereco atribuido pelo host, baud/line-coding,
DTR/RTS, break, MAC, packet-filter, estatisticas). Nao habilita
XS-PHY, ssusb/mtu3, TCPC, configfs, bind de UDC, enumeracao, host/OTG
nem VBUS; nao prova enumeracao no 7.3. Numero inventado = FAIL.
Qualquer *authorizes/*_authorized != False, requisicao executada,
feature remote-wakeup/test-mode, BOS/MS-OS, SuperSpeed, celula/gate
aprovado, sintetico/heranca como prova => FAIL.
usb6_avaliar_requisicao e descritivo: mesmo com todos os gates
descritos, authorizes=False.
"""
import copy
import json
import sys
from pathlib import Path

# Codigos bRequest/bmRequestType sao constantes das especificacoes
# USB 2.0 / CDC (nao medicao de HW): standard 0/1/3/5/6/8/9/10/11,
# CDC encapsulated 0x00/0x01, ACM 0x20-0x23, ECM 0x40/0x43/0x44.
ELEMENTOS = ["get-descriptor", "set-address", "set-configuration",
             "set-interface", "feature-endpoint-halt",
             "cdc-encapsulated", "ecm-packet-filter",
             "ecm-multicast-estatistica", "acm-line-coding",
             "acm-control-line-state", "acm-send-break"]
GATES = ["udc-ep0-binding", "descritor-vid-pid", "configfs-aplicado",
         "enumeracao-host-prova", "privacidade-identidade",
         "ok-explicito-hw"]

REGRAS_EP0 = {
    "setup_packet_bytes": 8, "ep0_max_packet_hs": 64,
    "estagios": ["setup", "data-opcional", "status"],
    "maximum_speed": "high-speed", "superspeed": False,
    "desconhecida_ou_nao_suportada": "stall-ep0",
    "stall_recuperacao": "proximo-setup-do-host-desenho",
    "wlength_sem_teto": False,
    "wlength_maior_que_descritor": "truncar-sem-padding-inventado",
    "padding_inventado": False, "timeout_ms": None,
    "retry_automatico_dispositivo": False,
    "set_descriptor": "stall-nao-suportado",
    "synch_frame": "stall-nao-suportado-sem-isochronous",
    "bos_descriptor": "stall-nao-desenhado",
    "ms_os_descriptor": "stall-nao-desenhado",
    "device_qualifier": "stall-nao-desenhado",
    "string_descriptor": "stall-ate-strings-gate",
    "remote_wakeup_feature": "stall-proibido",
    "test_mode_feature": "stall-proibido",
    "estado": "somente-desenho", "authorizes": False,
}


def _req(id_, escopo, bm, codigo, direcao, data_stage, valores,
         stall_quando):
    return {"id": id_, "escopo": escopo, "bm_request_type": bm,
            "b_request": codigo, "direcao": direcao,
            "data_stage": data_stage, "valores_desenho": valores,
            "stall_quando": stall_quando, "executado": False,
            "estado": "somente-desenho", "authorizes": False}


REQUISICOES = [
    _req("get-descriptor", "standard-device", "0x80", 6, "in",
         "device-config-iad-interface-endpoint-desenho-w5",
         {"tipos_permitidos": ["device", "configuration"],
          "tipos_stall": ["string", "bos", "device-qualifier",
                          "other-speed-configuration"],
          "conteudo": "descritor-desenho-w5-sem-vid-pid",
          "wlength_teto": "comprimento-canonico-do-descritor"},
         "tipo-nao-desenhado-ou-indice-invalido"),
    _req("set-address", "standard-device", "0x00", 5, "out",
         "nenhum",
         {"endereco_atribuido_pelo_host": None,
          "endereco_fixo_no_desenho": False,
          "aplicar": "apos-status-stage-desenho"},
         "wlength-nao-zero-ou-endereco-fora-de-1-127"),
    _req("set-configuration", "standard-device", "0x00", 9, "out",
         "nenhum",
         {"valores_permitidos": [0, 1],
          "valor_1": "config-desenho-w5-ecm-xor-acm",
          "valor_0": "nao-configurado-desenho"},
         "valor-diferente-de-0-ou-1"),
    _req("set-interface", "standard-interface", "0x01", 11, "out",
         "nenhum",
         {"ecm_data_altsettings": [0, 1], "acm_data_altsettings": [0],
          "control_altsettings": [0]},
         "altsetting-nao-desenhado-para-a-composicao"),
    _req("feature-endpoint-halt", "standard-endpoint", "0x02/0x82",
         "1/3/0", "out/in", "nenhum-ou-status-2-bytes-desenho",
         {"clear_set_feature_permitido": "endpoint-halt",
          "device_remote_wakeup": "stall-proibido",
          "test_mode": "stall-proibido",
          "halt_real_alegado": False},
         "feature-diferente-de-endpoint-halt"),
    _req("cdc-encapsulated", "cdc-interface", "0x21/0xa1", "0/1",
         "out/in", "payload-null-tbd",
         {"payload": None, "comprimento_payload": None,
          "comando_modem_alegado": False},
         "interface-nao-control-ou-comprimento-invalido"),
    _req("ecm-packet-filter", "cdc-ecm-interface", "0x21", 67, "out",
         "nenhum",
         {"packet_filter_bits": None, "mac_address": None,
          "imac_address_string": None,
          "promiscuo_alegado": False},
         "interface-nao-ecm-control"),
    _req("ecm-multicast-estatistica", "cdc-ecm-interface", "0x21/0xa1",
         "64/68", "out/in", "lista-ou-contador-null-tbd",
         {"multicast_filtros": None, "estatistica_contadores": None,
          "contagem_inventada": False},
         "interface-nao-ecm-control-ou-seletor-invalido"),
    _req("acm-line-coding", "cdc-acm-interface", "0x21/0xa1", "32/33",
         "out/in", "estrutura-7-bytes-valores-null-tbd",
         {"baud_rate": None, "stop_bits": None, "parity": None,
          "data_bits": None, "uart_real_alegada": False},
         "interface-nao-acm-control-ou-comprimento-diferente-de-7"),
    _req("acm-control-line-state", "cdc-acm-interface", "0x21", 34,
         "out", "nenhum",
         {"dtr_asserted": False, "rts_asserted": False,
          "sinal_real_alegado": False},
         "interface-nao-acm-control"),
    _req("acm-send-break", "cdc-acm-interface", "0x21", 35, "out",
         "nenhum",
         {"break_ms": None, "break_continuo_ffff": "stall-ate-gate",
          "break_executado": False},
         "interface-nao-acm-control"),
]

CHAVES_TOPO = {"lane", "kernel", "nao_flashable", "hw", "authorizes",
               "flash_authorized", "bind_authorized",
               "configfs_authorized", "enumeracao_authorized",
               "escrita_rodin_authorized", "realidade_herdada",
               "identidade_desenho", "regras_ep0", "requisicoes",
               "gates", "matriz_requisicao_gate", "evidencia",
               "fora_de_escopo"}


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


# Valores que nunca podem sair de null/false no desenho (inventar =
# FAIL), por id de requisicao: campo -> valor exigido.
_VALORES_TRAVADOS = {
    "set-address": {"endereco_atribuido_pelo_host": None,
                    "endereco_fixo_no_desenho": False},
    "cdc-encapsulated": {"payload": None, "comprimento_payload": None,
                         "comando_modem_alegado": False},
    "ecm-packet-filter": {"packet_filter_bits": None,
                          "mac_address": None,
                          "imac_address_string": None,
                          "promiscuo_alegado": False},
    "ecm-multicast-estatistica": {"multicast_filtros": None,
                                  "estatistica_contadores": None,
                                  "contagem_inventada": False},
    "acm-line-coding": {"baud_rate": None, "stop_bits": None,
                        "parity": None, "data_bits": None,
                        "uart_real_alegada": False},
    "acm-control-line-state": {"dtr_asserted": False,
                               "rts_asserted": False,
                               "sinal_real_alegado": False},
    "acm-send-break": {"break_ms": None, "break_executado": False},
}


def usb6_validar_requisicoes(requisicoes):
    """Regras semanticas das requisicoes de controle (fail-closed)."""
    e = []
    if not isinstance(requisicoes, list) or not requisicoes:
        return ["requisicoes vazio/ausente"]
    ids = []
    for r in requisicoes:
        if not isinstance(r, dict):
            e.append("requisicao nao-objeto")
            continue
        rid = r.get("id")
        ids.append(rid)
        if r.get("executado") is not False:
            e.append(f"{rid}: requisicao executada/alegada")
        if r.get("estado") != "somente-desenho":
            e.append(f"{rid}: requisicao nao-desenho")
        if not isinstance(r.get("stall_quando"), str) \
                or not r.get("stall_quando"):
            e.append(f"{rid}: sem politica de stall (fail-closed)")
        valores = r.get("valores_desenho")
        if not isinstance(valores, dict):
            e.append(f"{rid}: valores_desenho ausente")
            continue
        for campo, exigido in _VALORES_TRAVADOS.get(rid, {}).items():
            if valores.get(campo) is not exigido:
                e.append(f"{rid}.{campo} inventado/alegado "
                         f"(esperado {exigido!r})")
        if rid == "set-configuration" \
                and valores.get("valores_permitidos") != [0, 1]:
            e.append("set-configuration fora de {0,1} (config w5 = 1)")
        if rid == "set-interface" and (
                valores.get("ecm_data_altsettings") != [0, 1]
                or valores.get("acm_data_altsettings") != [0]):
            e.append("set-interface altsettings divergem do desenho w5")
        if rid == "feature-endpoint-halt" and (
                valores.get("device_remote_wakeup") != "stall-proibido"
                or valores.get("test_mode") != "stall-proibido"):
            e.append("feature remote-wakeup/test-mode nao-proibida")
        if rid == "get-descriptor" and (
                valores.get("tipos_permitidos")
                != ["device", "configuration"]):
            e.append("get-descriptor tipos fora do desenho w5 "
                     "(string/BOS/qualifier = stall)")
    if len(ids) != len(set(ids)):
        e.append("id de requisicao duplicado")
    if ids != ELEMENTOS:
        e.append("requisicoes divergentes/fora de ordem")
    return e


def usb6_requisicao(nome):
    """Copia canonica da requisicao (descritivo, authorizes=False)."""
    for r in REQUISICOES:
        if r["id"] == nome:
            return copy.deepcopy(r)
    return {"id": nome, "estado": "desconhecida", "authorizes": False}


def usb6_avaliar_requisicao(requisicao, gates_descritos):
    """Descritivo: nunca autoriza, mesmo com todos os gates descritos."""
    if requisicao not in ELEMENTOS \
            or not isinstance(gates_descritos, list) \
            or any(g not in GATES for g in gates_descritos):
        return {"requisicao": requisicao, "estado": "invalido",
                "authorizes": False, "bind_authorized": False}
    return {"requisicao": requisicao, "estado": "somente-desenho",
            "gates_descritos": list(gates_descritos),
            "authorizes": False, "bind_authorized": False,
            "enumeracao_authorized": False}


def validar(spec):
    e = []
    if not isinstance(spec, dict) or set(spec) != CHAVES_TOPO:
        e.append("chaves de topo divergentes (fail-closed)")
        if not isinstance(spec, dict):
            return e
    if spec.get("lane") != "w6-73-usb6" or spec.get("kernel") != "7.3":
        e.append("lane/kernel divergente")
    if spec.get("nao_flashable") is not True or spec.get("hw") != "HW0":
        e.append("nao_flashable/HW0 ausente")
    e += _varrer_authorizes(spec)

    her = spec.get("realidade_herdada", {})
    if not isinstance(her, dict):
        her = {}
    if her.get("mt6375_chg") != "UNBOUND" \
            or her.get("mt6375_tcpc") != "UNBOUND":
        e.append("chg/tcpc herdado nao-UNBOUND")
    if her.get("dts73_ssusb_mtu3_tcpc_phy_presentes") is not False:
        e.append("DTS 7.3 usb alegado presente sem prova")
    if her.get("heranca_como_prova_73") is not False:
        e.append("heranca 6.6 usada como prova 7.3")

    ident = spec.get("identidade_desenho", {})
    if not isinstance(ident, dict):
        ident = {}
    if ident.get("phy_tipo") != "xs-phy" \
            or ident.get("phy_tphy") is not False:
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

    regras = spec.get("regras_ep0", {})
    if isinstance(regras, dict):
        if regras.get("desconhecida_ou_nao_suportada") != "stall-ep0":
            e.append("requisicao desconhecida sem stall (fail-open)")
        if regras.get("timeout_ms") is not None:
            e.append("timeout EP0 inventado (esperado null)")
        if regras.get("wlength_sem_teto") is not False \
                or regras.get("padding_inventado") is not False:
            e.append("wLength sem teto / padding inventado")
        for campo in ("bos_descriptor", "ms_os_descriptor",
                      "device_qualifier", "set_descriptor",
                      "synch_frame"):
            if not str(regras.get(campo, "")).startswith("stall"):
                e.append(f"{campo} nao-stall no desenho")
    if regras != REGRAS_EP0:
        e.append("regras EP0 divergentes do canonico desenho")

    reqs = spec.get("requisicoes", [])
    e += usb6_validar_requisicoes(reqs)
    if reqs != REQUISICOES:
        e.append("requisicoes divergentes do canonico EP0/CDC "
                 "(codigo/bmRequestType/valores)")

    gates = spec.get("gates", [])
    if [g.get("id") for g in gates if isinstance(g, dict)] != GATES:
        e.append("gates divergentes/fora de ordem")
    for g in gates if isinstance(gates, list) else []:
        if not isinstance(g, dict) \
                or g.get("estado") not in ("pendente", "bloqueado"):
            e.append(f"gate {g.get('id') if isinstance(g, dict) else '?'}"
                     " aprovado/desconhecido")

    matriz = spec.get("matriz_requisicao_gate", {})
    if not isinstance(matriz, dict) or sorted(matriz) != sorted(ELEMENTOS):
        e.append("matriz requisicao x gate incompleta")
    else:
        for el in ELEMENTOS:
            linha = matriz.get(el, {})
            if not isinstance(linha, dict) \
                    or sorted(linha) != sorted(GATES):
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
    for chave in ("sintetico_como_prova", "trace_setup_como_enumeracao",
                  "usbmon_66_como_prova_73", "captura_como_bind",
                  "enumeracao_73_alegada"):
        if ev.get(chave) is not False:
            e.append(f"evidencia.{chave} != false")
    if ev.get("sha256") is not None:
        e.append("sha256 de evidencia inventado (esperado null)")

    fora = spec.get("fora_de_escopo", [])
    for item in ("flash", "reboot", "ufs", "dl0", "bind-udc",
                 "configfs-aplicado", "enumeracao-real", "vbus-source",
                 "superspeed", "bos-ms-os", "test-mode",
                 "remote-wakeup-feature", "endereco-fixo",
                 "baud-inventado", "mac-inventado"):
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
    print("PASS desenho inerte w6-73-usb6 (authorizes=false)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
