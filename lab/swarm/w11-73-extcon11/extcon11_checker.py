#!/usr/bin/env python3
"""w11-73-extcon11: checker fail-closed extcon (desenho, NAO-FLASHABLE, HW=0).

Eixo novo vs w9-73-typecpd9 (PD/PDO/roles/alt-mode): aqui o framework
extcon -- estados/cabos, provider, transicoes, deteccao ID/VBUS/BC1.2,
notifier/uevent/sysfs e consumidores. Desenho null: nenhum estado atual,
attached, provider ou deteccao alegados sem prova HW. Nunca autoriza.
"""
import json, sys

GATES = ['provider-binding', 'dts-extcon', 'estado-prova-hw',
         'consumidor-prova', 'debounce-medicao', 'ok-explicito-hw']
ESTADOS = ['usb', 'usb-host', 'chg-usb-sdp', 'chg-usb-cdp', 'chg-usb-dcp',
           'chg-usb-aca', 'jack-headphone', 'jack-microphone']
TRANSICOES = ['detached-para-usb', 'usb-para-detached',
              'detached-para-usb-host', 'usb-host-para-detached',
              'sdp-para-cdp', 'cdp-para-dcp', 'jack-in-para-jack-out']
CONSUMIDORES = ['usb-gadget', 'usb-host', 'charger', 'audio-jack']
ITENS = ['provider', 'estado-usb', 'estado-usb-host',
         'estado-chg-sdp-cdp-dcp', 'estado-aca', 'estado-jack',
         'notifier-uevent', 'consumidores', 'sysfs-state']
MATRIZ = {k: list(v) for k, v in {
    'provider': 'BBBBPB', 'estado-usb': 'BBBBPB',
    'estado-usb-host': 'BBBBPB', 'estado-chg-sdp-cdp-dcp': 'BBBBBB',
    'estado-aca': 'BBBBBB', 'estado-jack': 'BBBBPB',
    'notifier-uevent': 'BBBBBB', 'consumidores': 'BBBBBB',
    'sysfs-state': 'BBBBBB'}.items()}
TOPO = {"lane", "status", "hw_proof", "authorizes", "flash_authorized",
        "herdado", "provider", "estados", "transicoes", "deteccao",
        "notifier", "consumidores", "gates", "matriz_item_gate", "evidencia"}
HERDADO = {"dts_73": "ssusb/mtu3+tcpc+phy ausentes", "mt6375_tcpc": "UNBOUND",
           "mt6375_chg": "UNBOUND", "tcpc_proposta_merged": False,
           "phy": "XS-PHY", "mtu3_fallback": "mediatek,mtu3",
           "maximum_speed": "high-speed", "vbus_mv": None,
           "heranca_como_prova_73": False}


def _scan_auth(obj, erros, caminho=""):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if (k == "authorizes" or k.endswith("_authorized")) and v is not False:
                erros.append(f"authorizes!=false em {caminho}/{k}: {v!r}")
            _scan_auth(v, erros, f"{caminho}/{k}")
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            _scan_auth(v, erros, f"{caminho}[{i}]")


def _ids(obj):
    if not isinstance(obj, list):
        return None
    return [x.get("id") if isinstance(x, dict) else None for x in obj]


def extcon11_validar(spec):
    erros = []
    if not isinstance(spec, dict) or not spec:
        return ["spec vazio ou nao-objeto"]
    if set(spec) != TOPO:
        erros.append(f"chaves de topo != canonicas: {sorted(set(spec) ^ TOPO)}")
    _scan_auth(spec, erros)
    if spec.get("lane") != "w11-73-extcon11":
        erros.append("lane incorreta")
    if spec.get("status") != "NAO-FLASHABLE":
        erros.append("status != NAO-FLASHABLE")
    # bool-int: False == 0 e True == 1 nao podem passar como hw_proof
    if type(spec.get("hw_proof")) is not int or spec.get("hw_proof") != 0:
        erros.append("hw_proof != 0 (int exato, HW=0)")
    if spec.get("herdado") != HERDADO:
        erros.append(f"herdado diverge do canonico: {spec.get('herdado')!r}")

    p = spec.get("provider", {})
    if not isinstance(p, dict):
        erros.append("provider nao-objeto"); p = {}
    # null honesto: suportado nem True nem False sem prova
    for k in ("suportado", "nome", "provider_atual", "of_node",
              "dev_name", "cable_count"):
        if p.get(k) is not None:
            erros.append(f"provider.{k} != null (desenho null): {p.get(k)!r}")
    for k in ("registrado", "bound"):
        if p.get(k) is not False:
            erros.append(f"provider.{k} != false")

    estados = spec.get("estados", [])
    if _ids(estados) != ESTADOS:
        erros.append(f"estados != canonicos: {_ids(estados)}")
    for e in estados if isinstance(estados, list) else []:
        if not isinstance(e, dict):
            erros.append("estado nao-objeto"); continue
        if set(e) != {"id", "estado_atual", "attached", "valor_raw",
                      "notificado", "consumidor"}:
            erros.append(f"estado {e.get('id')} chaves != canonicas")
        # attached null honesto: nem conectado nem desconectado sem prova
        for k in ("estado_atual", "attached", "valor_raw", "consumidor"):
            if e.get(k) is not None:
                erros.append(f"estado {e.get('id')}.{k} != null: {e.get(k)!r}")
        if e.get("notificado") is not False:
            erros.append(f"estado {e.get('id')}.notificado != false")

    trans = spec.get("transicoes", [])
    if _ids(trans) != TRANSICOES:
        erros.append(f"transicoes != canonicas: {_ids(trans)}")
    for t in trans if isinstance(trans, list) else []:
        if not isinstance(t, dict):
            erros.append("transicao nao-objeto"); continue
        if t.get("executada") is not False:
            erros.append(f"transicao {t.get('id')}.executada != false")
        for k in ("timestamp", "seq"):
            if t.get(k) is not None:
                erros.append(f"transicao {t.get('id')}.{k} != null")

    d = spec.get("deteccao", {})
    if not isinstance(d, dict):
        erros.append("deteccao nao-objeto"); d = {}
    for k in ("id_pin", "vbus_detect", "bc12_tipo", "debounce_ms",
              "limiar_mv", "irq", "gpio", "adc_canal"):
        if d.get(k) is not None:
            erros.append(f"deteccao.{k} != null (sem medicao): {d.get(k)!r}")
    for k in ("poll_executado", "irq_disparada"):
        if d.get(k) is not False:
            erros.append(f"deteccao.{k} != false")

    n = spec.get("notifier", {})
    if not isinstance(n, dict):
        erros.append("notifier nao-objeto"); n = {}
    for k in ("eventos_emitidos", "sysfs_state", "sysfs_name"):
        if n.get(k) is not None:
            erros.append(f"notifier.{k} != null: {n.get(k)!r}")
    for k in ("registrado", "uevent_emitido", "blocking_notifier_executado"):
        if n.get(k) is not False:
            erros.append(f"notifier.{k} != false")

    cons = spec.get("consumidores", [])
    if _ids(cons) != CONSUMIDORES:
        erros.append(f"consumidores != canonicos: {_ids(cons)}")
    for c in cons if isinstance(cons, list) else []:
        if not isinstance(c, dict):
            erros.append("consumidor nao-objeto"); continue
        if c.get("ligado") is not False:
            erros.append(f"consumidor {c.get('id')}.ligado != false")
        if c.get("estado_recebido") is not None:
            erros.append(f"consumidor {c.get('id')}.estado_recebido != null")

    gates = spec.get("gates", [])
    if _ids(gates) != GATES:
        erros.append("gates fora da ordem canonica")
    for g in gates if isinstance(gates, list) else []:
        if not isinstance(g, dict) or g.get("estado") not in ("bloqueado", "pendente"):
            erros.append(f"gate {g.get('id') if isinstance(g, dict) else g} "
                         f"estado aprovado/invalido")
    if spec.get("matriz_item_gate") != MATRIZ:
        erros.append("matriz_item_gate != canonica 9x6 (so B/P, sem celula aprovada)")

    ev = spec.get("evidencia", {})
    if not isinstance(ev, dict):
        erros.append("evidencia nao-objeto"); ev = {}
    if ev.get("sha256") is not None:
        erros.append("evidencia.sha256 inventado")
    for k in ("sintetico_como_prova", "log_66_como_prova",
              "dmesg_como_prova", "sysfs_como_prova"):
        if ev.get(k) is not False:
            erros.append(f"evidencia.{k} != false")
    return erros


def extcon11_avaliar(spec, gates_descritos=()):
    """Descritivo: mesmo com todos os gates descritos, nunca autoriza."""
    erros = extcon11_validar(spec)
    return {"ok_desenho": not erros, "erros": erros, "authorizes": False,
            "estado_alegado": False, "gates_descritos": list(gates_descritos)}


def main(argv):
    if len(argv) != 2:
        print("uso: extcon11_checker.py <spec.json>"); return 2
    try:
        with open(argv[1], encoding="utf-8") as f:
            spec = json.loads(f.read())
    except Exception as e:
        print(f"FAIL: leitura {e}"); return 1
    erros = extcon11_validar(spec)
    if erros:
        for e in erros:
            print(f"FAIL: {e}")
        return 1
    print("PASS desenho extcon11 (NAO-FLASHABLE, HW=0, authorizes=false)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
