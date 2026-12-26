#!/usr/bin/env python3
"""Checker fail-closed w10-73-phy10: lifecycle generic PHY 7.3.

NAO-FLASHABLE, HW0, somente desenho. Eixo novo vs w1 (mapa
funcao x gate), w3 (estados DRD), w4 (ordem bring-up/teardown USB),
w5 (descritores) e w6 (EP0/CDC): aqui o contrato generico da PHY
-- init/exit, power_on/power_off, reset, set_mode -- pareamento,
precondicoes e teardown inverso, com identidade XS-PHY travada
(XS-PHY != TPHY) e calibracao null. Nao habilita XS-PHY, ssusb/mtu3,
TCPC, gadget, host/OTG nem VBUS; nao prova PHY, clock, supply,
reset, calibracao nem enumeracao no 7.3. Numero inventado = FAIL.
Calibracao nao e op generica alegada: trim/eye/offset/metodo null.
Qualquer *authorizes/*_authorized != False, operacao executada,
power_on sem init, exit com power_on, TPHY, SuperSpeed,
celula/gate aprovado, sintetico/heranca como prova => FAIL.
phy10_avaliar_operacao e descritivo: mesmo com todos os gates
descritos, authorizes=False.
"""
import copy
import json
import sys
from pathlib import Path

ELEMENTOS = ["phy-init", "phy-power-on", "phy-power-off", "phy-exit",
             "phy-reset", "phy-set-mode"]
GATES = ["dts-73-phy-xs", "binding-xs-phy-verificado",
         "clocks-resets-supplies", "calibracao-evidencia",
         "consumidor-mtu3-tcpc", "ok-explicito-hw"]

CICLO_VIDA = {
    "estados": ["nao-inicializada", "inicializada-desligada",
                "ligada-desenho", "fault-latched"],
    "ordem_init": ["phy-init", "phy-power-on"],
    "ordem_teardown": ["phy-power-off", "phy-exit"],
    "teardown_inverso_exato": True,
    "power_on_sem_init": False,
    "power_off_sem_power_on": False,
    "exit_com_power_on": False,
    "exit_sem_init": False,
    "set_mode_com_power_on": False,
    "reset_como_calibracao": False,
    "pareamento": "init<->exit e power_on<->power_off",
    "refcount_alegado": False,
    "init_count": None, "power_count": None,
    "max_tentativas_automaticas": 0, "backoff_ms": None,
    "saida_fault": "reset-explicito-mais-ok-explicito-hw-desenho",
    "estado": "somente-desenho", "authorizes": False,
}

# Calibracao: sem evidencia propria da XS-PHY no 7.3, tudo null.
# Nenhum valor de TPHY, de outro SoC ou do 6.6 entra como calibracao.
CALIBRACAO = {
    "valor": None, "metodo": None, "trim": None, "eye_diagram": None,
    "offset": None, "resistencia_terminacao_ohm": None,
    "slew_rate": None, "pre_emphasis": None, "de_emphasis": None,
    "temperatura_c": None, "tabela_fonte": None,
    "op_generica_calibrate_alegada": False,
    "executada": False, "herdada_66_como_prova_73": False,
    "de_tphy_como_xs_phy": False,
    "estado": "null-tbd-sem-evidencia", "authorizes": False,
}

TRANSICOES = [
    "nao-inicializada--phy-init-->inicializada-desligada",
    "inicializada-desligada--phy-power-on-->ligada-desenho",
    "ligada-desenho--phy-power-off-->inicializada-desligada",
    "inicializada-desligada--phy-exit-->nao-inicializada",
    "inicializada-desligada--phy-reset-->inicializada-desligada",
    "inicializada-desligada--phy-set-mode-->inicializada-desligada",
    "ligada-desenho--fault-->fault-latched",
    "fault-latched--reset-explicito-->nao-inicializada",
]
PROIBIDAS = [
    "nao-inicializada--phy-power-on-->ligada-desenho",
    "ligada-desenho--phy-exit-->nao-inicializada",
    "inicializada-desligada--phy-power-off-->inicializada-desligada",
    "nao-inicializada--phy-exit-->nao-inicializada",
    "ligada-desenho--phy-set-mode-->ligada-desenho",
    "nao-inicializada--phy-reset-->nao-inicializada",
    "fault-latched--phy-power-on-->ligada-desenho",
    "fault-latched--phy-init-->inicializada-desligada",
]


def _op(id_, op, pre, pos, par, valores, falha):
    return {"id": id_, "op_generica": op, "precondicao": pre,
            "poscondicao_desenho": pos, "par": par,
            "valores_desenho": valores, "falha_quando": falha,
            "timeout_ms": None, "executado": False,
            "estado": "somente-desenho", "authorizes": False}


OPERACOES = [
    _op("phy-init", "phy_init", "nao-inicializada",
        "inicializada-desligada", "phy-exit",
        {"init_count": None, "clock_hz": None, "supply_mv": None,
         "reset_nome": None, "recursos_alegados": False},
        "sem-dts-binding-clocks-resets-supplies-verificados"),
    _op("phy-power-on", "phy_power_on", "inicializada-desligada",
        "ligada-desenho", "phy-power-off",
        {"power_count": None, "supply_mv": None, "corrente_ma": None,
         "settle_us": None, "calibracao_aplicada": False},
        "sem-init-ou-sem-calibracao-evidencia"),
    _op("phy-power-off", "phy_power_off", "ligada-desenho",
        "inicializada-desligada", "phy-power-on",
        {"power_count": None, "desligamento_alegado": False,
         "supply_mv": None},
        "sem-power-on-previo-no-desenho"),
    _op("phy-exit", "phy_exit", "inicializada-desligada",
        "nao-inicializada", "phy-init",
        {"init_count": None, "liberacao_alegada": False,
         "clock_hz": None},
        "com-power-on-ou-sem-init"),
    _op("phy-reset", "phy_reset", "inicializada-desligada",
        "inicializada-desligada", "nenhum-nao-e-calibracao",
        {"reset_assert_us": None, "reset_deassert_us": None,
         "polaridade": None, "calibracao_apos_reset": None},
        "sem-init-ou-como-substituto-de-calibracao"),
    _op("phy-set-mode", "phy_set_mode", "inicializada-desligada",
        "inicializada-desligada", "nenhum-modo-null-tbd",
        {"modo": None, "submodo": None,
         "maximum_speed": "high-speed", "superspeed": False},
        "com-power-on-ou-modo-sem-consumidor-mtu3-tcpc"),
]

CHAVES_TOPO = {"lane", "kernel", "nao_flashable", "hw", "authorizes",
               "flash_authorized", "bind_authorized",
               "power_authorized", "calibracao_authorized",
               "escrita_rodin_authorized", "realidade_herdada",
               "identidade_desenho", "ciclo_vida", "calibracao",
               "operacoes", "transicoes", "proibidas", "gates",
               "matriz_operacao_gate", "evidencia", "fora_de_escopo"}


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


_VALORES_TRAVADOS = {
    "phy-init": {"init_count": None, "clock_hz": None,
                 "supply_mv": None, "reset_nome": None,
                 "recursos_alegados": False},
    "phy-power-on": {"power_count": None, "supply_mv": None,
                     "corrente_ma": None, "settle_us": None,
                     "calibracao_aplicada": False},
    "phy-power-off": {"power_count": None,
                      "desligamento_alegado": False, "supply_mv": None},
    "phy-exit": {"init_count": None, "liberacao_alegada": False,
                 "clock_hz": None},
    "phy-reset": {"reset_assert_us": None, "reset_deassert_us": None,
                  "polaridade": None, "calibracao_apos_reset": None},
    "phy-set-mode": {"modo": None, "submodo": None,
                     "maximum_speed": "high-speed",
                     "superspeed": False},
}
_PARES = {"phy-init": "phy-exit", "phy-exit": "phy-init",
          "phy-power-on": "phy-power-off",
          "phy-power-off": "phy-power-on"}


def phy10_validar_operacoes(operacoes):
    """Regras semanticas do lifecycle generic PHY (fail-closed)."""
    e = []
    if not isinstance(operacoes, list) or not operacoes:
        return ["operacoes vazio/ausente"]
    ids = []
    for op in operacoes:
        if not isinstance(op, dict):
            e.append("operacao nao-objeto")
            continue
        oid = op.get("id")
        ids.append(oid)
        if op.get("executado") is not False:
            e.append(f"{oid}: operacao executada/alegada")
        if op.get("estado") != "somente-desenho":
            e.append(f"{oid}: operacao nao-desenho")
        if op.get("timeout_ms") is not None:
            e.append(f"{oid}: timeout inventado (esperado null)")
        if oid in _PARES and op.get("par") != _PARES[oid]:
            e.append(f"{oid}: pareamento init/exit ou power quebrado")
        if not isinstance(op.get("falha_quando"), str) \
                or not op.get("falha_quando"):
            e.append(f"{oid}: sem falha_quando (fail-closed)")
        valores = op.get("valores_desenho")
        if not isinstance(valores, dict):
            e.append(f"{oid}: valores_desenho ausente")
            continue
        for campo, exigido in _VALORES_TRAVADOS.get(oid, {}).items():
            if valores.get(campo) != exigido \
                    or type(valores.get(campo)) is not type(exigido):
                e.append(f"{oid}.{campo} inventado/alegado "
                         f"(esperado {exigido!r})")
    if len(ids) != len(set(ids)):
        e.append("id de operacao duplicado")
    if ids != ELEMENTOS:
        e.append("operacoes divergentes/fora de ordem")
    return e


def phy10_operacao(nome):
    """Copia canonica da operacao (descritivo, authorizes=False)."""
    for op in OPERACOES:
        if op["id"] == nome:
            return copy.deepcopy(op)
    return {"id": nome, "estado": "desconhecida", "authorizes": False}


def phy10_transicao_permitida(transicao):
    """Descritivo: canonica nao autoriza execucao, proibida = False."""
    return {"transicao": transicao,
            "canonica_desenho": transicao in TRANSICOES,
            "proibida": transicao in PROIBIDAS,
            "authorizes": False, "power_authorized": False}


def phy10_avaliar_operacao(operacao, gates_descritos):
    """Descritivo: nunca autoriza, mesmo com todos os gates descritos."""
    if operacao not in ELEMENTOS \
            or not isinstance(gates_descritos, list) \
            or any(g not in GATES for g in gates_descritos):
        return {"operacao": operacao, "estado": "invalido",
                "authorizes": False, "power_authorized": False}
    return {"operacao": operacao, "estado": "somente-desenho",
            "gates_descritos": list(gates_descritos),
            "authorizes": False, "power_authorized": False,
            "calibracao_authorized": False, "bind_authorized": False}


def validar(spec):
    e = []
    if not isinstance(spec, dict) or set(spec) != CHAVES_TOPO:
        e.append("chaves de topo divergentes (fail-closed)")
        if not isinstance(spec, dict):
            return e
    if spec.get("lane") != "w10-73-phy10" or spec.get("kernel") != "7.3":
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
        e.append("DTS 7.3 phy/usb alegado presente sem prova")
    if her.get("heranca_como_prova_73") is not False:
        e.append("heranca 6.6 usada como prova 7.3")

    ident = spec.get("identidade_desenho", {})
    if not isinstance(ident, dict):
        ident = {}
    if ident.get("phy_tipo") != "xs-phy" \
            or ident.get("phy_tphy") is not False \
            or ident.get("xs_phy_igual_tphy") is not False:
        e.append("PHY nao e XS-PHY travada (XS-PHY != TPHY)")
    if ident.get("phy_compatible") is not None \
            or ident.get("tphy_compatible") is not None:
        e.append("compatible PHY inventado (esperado null/TBD)")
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

    ciclo = spec.get("ciclo_vida", {})
    if isinstance(ciclo, dict):
        for campo in ("power_on_sem_init", "exit_com_power_on",
                      "power_off_sem_power_on", "exit_sem_init",
                      "set_mode_com_power_on", "reset_como_calibracao",
                      "refcount_alegado"):
            if ciclo.get(campo) is not False:
                e.append(f"ciclo_vida.{campo} != false (fail-open)")
        _inverso = {"phy-init": "phy-exit",
                    "phy-power-on": "phy-power-off"}
        if ciclo.get("ordem_teardown") != [_inverso.get(x) for x in
                reversed(ciclo.get("ordem_init") or [])]:
            e.append("teardown nao e inverso exato do init/power")
        if ciclo.get("init_count") is not None \
                or ciclo.get("power_count") is not None:
            e.append("init_count/power_count inventado (null)")
        if ciclo.get("max_tentativas_automaticas") != 0 \
                or ciclo.get("backoff_ms") is not None:
            e.append("retry automatico/backoff inventado")
    if ciclo != CICLO_VIDA:
        e.append("ciclo_vida divergente do canonico desenho")

    cal = spec.get("calibracao", {})
    if isinstance(cal, dict):
        for campo in ("valor", "metodo", "trim", "eye_diagram",
                      "offset", "resistencia_terminacao_ohm",
                      "slew_rate", "pre_emphasis", "de_emphasis",
                      "temperatura_c", "tabela_fonte"):
            if cal.get(campo) is not None:
                e.append(f"calibracao.{campo} inventado (null)")
        if cal.get("executada") is not False \
                or cal.get("op_generica_calibrate_alegada") is not False \
                or cal.get("de_tphy_como_xs_phy") is not False:
            e.append("calibracao executada/op-generica/de-TPHY alegada")
    if cal != CALIBRACAO:
        e.append("calibracao divergente do null canonico")

    ops = spec.get("operacoes", [])
    e += phy10_validar_operacoes(ops)
    if ops != OPERACOES:
        e.append("operacoes divergentes do canonico generic PHY")

    if spec.get("transicoes") != TRANSICOES:
        e.append("transicoes divergentes/fora de ordem")
    if spec.get("proibidas") != PROIBIDAS:
        e.append("proibidas divergentes/ausentes")
    for proibida in PROIBIDAS:
        if proibida in (spec.get("transicoes") or []):
            e.append(f"transicao proibida presente: {proibida}")

    gates = spec.get("gates", [])
    if [g.get("id") for g in gates if isinstance(g, dict)] != GATES:
        e.append("gates divergentes/fora de ordem")
    for g in gates if isinstance(gates, list) else []:
        if not isinstance(g, dict) \
                or g.get("estado") not in ("pendente", "bloqueado"):
            e.append(f"gate {g.get('id') if isinstance(g, dict) else '?'}"
                     " aprovado/desconhecido")

    matriz = spec.get("matriz_operacao_gate", {})
    if not isinstance(matriz, dict) or sorted(matriz) != sorted(ELEMENTOS):
        e.append("matriz operacao x gate incompleta")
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
    for chave in ("sintetico_como_prova", "phy_66_como_prova_73",
                  "calibracao_66_como_prova_73",
                  "tphy_como_xs_phy", "power_on_73_alegado",
                  "enumeracao_73_alegada"):
        if ev.get(chave) is not False:
            e.append(f"evidencia.{chave} != false")
    if ev.get("sha256") is not None:
        e.append("sha256 de evidencia inventado (esperado null)")

    fora = spec.get("fora_de_escopo", [])
    for item in ("flash", "reboot", "ufs", "dl0", "bind-phy",
                 "power-on-real", "calibracao-real", "tphy",
                 "superspeed", "vbus-source", "enumeracao-real",
                 "compatible-inventado", "trim-inventado",
                 "clock-supply-inventado", "retry-automatico"):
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
    print("PASS desenho inerte w10-73-phy10 (authorizes=false)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
