#!/usr/bin/env python3
"""Checker fail-closed w12-73-usb12. Descritivo: nunca autoriza nada."""
import copy
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from usb12_model import USB12_ELEMENTOS, USB12_ENDPOINTS, USB12_GATES, USB12_ORDEM

TOP = {"lane", "kernel", "dispositivo", "status", "hw_proof", "authorizes",
       "flash_authorized", "bind_authorized", "configfs_authorized",
       "vbus_authorized", "herdado", "referencia_66", "device", "config",
       "composicao", "iads", "interfaces", "endpoints", "configfs_desenho",
       "provas", "gates", "matriz_elemento_gate"}


def _scan_auth(obj, erros, caminho=""):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if (k.endswith("authorizes") or k.endswith("_authorized")) and v is not False:
                erros.append(f"authorizes!=false:{caminho}{k}")
            _scan_auth(v, erros, caminho + k + ".")
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            _scan_auth(v, erros, f"{caminho}{i}.")


def _eq(erros, nome, obtido, esperado):
    # bool nao e int aqui: True != 1 para fins de desenho travado.
    if type(obtido) is not type(esperado) or obtido != esperado:
        erros.append(f"{nome}:{obtido!r}!={esperado!r}")


def usb12_validar(spec):
    erros = []
    if not isinstance(spec, dict) or not spec:
        return ["spec-vazio-ou-nao-dict"]
    if set(spec) != TOP:
        erros.append(f"chaves-topo:{sorted(set(spec) ^ TOP)}")
    _scan_auth(spec, erros)
    for k, v in [("lane", "w12-73-usb12"), ("kernel", "7.3"),
                 ("dispositivo", "rodin-mt6899"), ("status", "NAO-FLASHABLE"),
                 ("hw_proof", 0)]:
        _eq(erros, k, spec.get(k), v)
    h = spec.get("herdado") or {}
    for k, v in [("dts_73_usb_presente", False), ("mt6375_chg", "UNBOUND"),
                 ("mt6375_tcpc", "UNBOUND"), ("phy", "XS-PHY"),
                 ("mtu3_compatible", "mediatek,mtu3"), ("tcpc_mt6375", "proposta"),
                 ("maximum_speed", "high-speed"), ("vbus_dono", "nenhum-ate-gate"),
                 ("vbus_mv", None), ("vusb33_e_vbus", False),
                 ("remote_wakeup", False)]:
        _eq(erros, "herdado." + k, h.get(k), v)
    r = spec.get("referencia_66") or {}
    # 0 drops e referencia 6.6; qualquer numero 7.3 derivado dela e FAIL.
    for k, v in [("ecm_drops", 0), ("somente_referencia", True),
                 ("como_prova_73", False), ("drops_73", None),
                 ("throughput_73", None), ("latencia_73_ms", None)]:
        _eq(erros, "referencia_66." + k, r.get(k), v)
    d = spec.get("device") or {}
    for k, v in [("bcd_usb", "2.00-desenho"), ("classe", "ef/02/01"),
                 ("b_max_packet_size0", 64), ("b_num_configurations", 1),
                 ("id_vendor", None), ("id_product", None), ("bcd_device", None),
                 ("manufacturer", None), ("product", None), ("serial", None),
                 ("serial_derivado_de_hw", False), ("langids", [])]:
        _eq(erros, "device." + k, d.get(k), v)
    c = spec.get("config") or {}
    for k, v in [("valor", 1), ("b_num_interfaces", 4), ("remote_wakeup", False),
                 ("self_powered", None), ("b_max_power", None),
                 ("aplicada", False), ("enumerada", False)]:
        _eq(erros, "config." + k, c.get(k), v)
    comp = spec.get("composicao") or {}
    for k, v in [("modo", "ecm+acm-composto-desenho"), ("funcoes", ["ecm", "acm"]),
                 ("simultaneo_no_desenho", True), ("simultaneo_executado", False),
                 ("somente_desenho", True), ("executado", False), ("udc", None),
                 ("mac_ecm", None), ("i_mac_address", None), ("acm_baud", None),
                 ("acm_dtr_assertado", False), ("acm_rts_assertado", False)]:
        _eq(erros, "composicao." + k, comp.get(k), v)
    iads = spec.get("iads")
    esperado_iads = [("ecm", 0, 2, "02/06/00", 8), ("acm", 2, 2, "02/02/01", 8)]
    obtido = [(x.get("funcao"), x.get("b_first_interface"), x.get("b_interface_count"),
               x.get("classe"), x.get("b_length")) for x in iads] if isinstance(iads, list) else None
    if obtido != esperado_iads:
        erros.append(f"iads:{obtido!r}")
    ifs = spec.get("interfaces")
    esperado_ifs = [(0, "ecm", "control", "02/06/00", [(0, ["ecm-notify"])]),
                    (1, "ecm", "data", "0a/00/00", [(0, []), (1, ["ecm-bulk-out", "ecm-bulk-in"])]),
                    (2, "acm", "control", "02/02/01", [(0, ["acm-notify"])]),
                    (3, "acm", "data", "0a/00/00", [(0, ["acm-bulk-out", "acm-bulk-in"])])]
    try:
        obtido_ifs = [(x["numero"], x["funcao"], x["papel"], x["classe"],
                       [(a["alt"], a["endpoints"]) for a in x["altsettings"]]) for x in ifs]
    except Exception:
        obtido_ifs = None
    if obtido_ifs != esperado_ifs:
        erros.append(f"interfaces:{obtido_ifs!r}")
    eps = spec.get("endpoints")
    try:
        obtido_eps = [(x["nome"], x["funcao"], x["tipo"], x["direcao"], x["teto_bytes"])
                      for x in eps]
        for x in eps:
            for k, v in [("endereco", None), ("w_max_packet_size", None),
                         ("b_interval", None), ("alocacao", "auto-tbd-udc")]:
                _eq(erros, f"endpoint.{x.get('nome')}.{k}", x.get(k), v)
            if isinstance(x.get("teto_bytes"), bool) or not isinstance(x.get("teto_bytes"), int) or x["teto_bytes"] <= 0:
                erros.append(f"endpoint-teto-invalido:{x.get('nome')}")
    except Exception:
        obtido_eps = None
    if obtido_eps != USB12_ENDPOINTS:
        erros.append(f"endpoints:{obtido_eps!r}")
    if isinstance(eps, list):
        nomes = [x.get("nome") for x in eps if isinstance(x, dict)]
        if len(nomes) != len(set(nomes)):
            erros.append("endpoint-duplicado")
    cf = spec.get("configfs_desenho") or {}
    for k, v in [("aplicado", False),
                 ("funcoes", ["ecm.<instancia-tbd>", "acm.<instancia-tbd>"]),
                 ("links_config", ["ecm.<instancia-tbd>", "acm.<instancia-tbd>"]),
                 ("ordem", USB12_ORDEM), ("teardown", list(reversed(USB12_ORDEM))),
                 ("timeout_ms", None), ("max_tentativas_automaticas", 0)]:
        _eq(erros, "configfs." + k, cf.get(k), v)
    p = spec.get("provas") or {}
    for k in ("sintetico_como_prova", "heranca_como_prova_73", "configfs_como_prova",
              "enumeracao_como_prova", "sha256_evidencia"):
        _eq(erros, "provas." + k, p.get(k), None if k == "sha256_evidencia" else False)
    gates = spec.get("gates")
    if not isinstance(gates, list) or [g.get("nome") for g in gates if isinstance(g, dict)] != USB12_GATES:
        erros.append("gates-ordem")
    elif any(g.get("estado") not in ("pendente", "bloqueado") for g in gates):
        erros.append("gate-aprovado-ou-invalido")
    m = spec.get("matriz_elemento_gate")
    if not isinstance(m, dict) or list(m) != USB12_ELEMENTOS:
        erros.append("matriz-elementos")
    else:
        for el, linha in m.items():
            if not isinstance(linha, list) or len(linha) != len(USB12_GATES) or any(v not in ("B", "P") for v in linha):
                erros.append(f"matriz-linha:{el}")
    texto = json.dumps(spec, sort_keys=True)
    for proibido in ("SuperSpeed", "TPHY", "mediatek,mt6899", "isochronous"):
        if proibido in texto:
            erros.append(f"proibido:{proibido}")
    return erros


def usb12_avaliar(spec, elemento, gates_descritos=()):
    """Descritivo mesmo com todos os gates descritos: authorizes=false."""
    erros = usb12_validar(spec)
    if elemento not in USB12_ELEMENTOS:
        erros.append(f"elemento-desconhecido:{elemento}")
    if any(g not in USB12_GATES for g in gates_descritos):
        erros.append("gate-desconhecido")
    return {"elemento": elemento, "valido_desenho": not erros, "erros": erros,
            "authorizes": False, "hw_proof": 0, "status": "NAO-FLASHABLE"}


def usb12_mutar(spec, caminho, valor):
    novo = copy.deepcopy(spec)
    alvo = novo
    for parte in caminho[:-1]:
        alvo = alvo[parte]
    alvo[caminho[-1]] = valor
    return novo


def main(argv):
    if len(argv) != 2:
        print("uso: usb12_checker.py <spec.json>", file=sys.stderr)
        return 2
    try:
        spec = json.loads(Path(argv[1]).read_text(encoding="utf-8"))
    except Exception as exc:
        print(f"FAIL leitura: {exc}")
        return 1
    erros = usb12_validar(spec)
    if erros:
        print("FAIL " + "; ".join(erros))
        return 1
    print("PASS desenho w12-73-usb12 NAO-FLASHABLE HW=0 authorizes=false")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
