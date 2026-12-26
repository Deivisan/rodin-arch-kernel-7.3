#!/usr/bin/env python3
"""Checker fail-closed w1-73-led (offline, stdlib, multi-doc).

PASS = docs coerentes e ainda NO_GO_LED_HW/NAO-FLASHABLE.
Nunca autoriza load/flash/escrita em LED; prova_hw=0; nenhum canal
confirmado, nenhum limite numerico sem fonte/medicao.
Uso: check_led.py [--fixture fixtures/x.json] (rc 0 PASS,1 FAIL,2 erro)"""
import copy, json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
FILES = {"matriz": "matriz-gate-evidencia.json", "canais": "canais.json",
         "limites": "limites-desconhecidos.json"}
GATES = ["LED_CONTROLLER_DESCONHECIDO_73", "DT_LED_AUSENTE_73",
         "CANAL_MAPEAMENTO_DESCONHECIDO", "MAX_BRIGHTNESS_CORRENTE_SEM_FONTE",
         "TORCH_FLASH_STROBE_TIMEOUT_SEM_PROVA", "THERMAL_DERATING_SEM_PERFIL",
         "TRIGGER_DEFAULT_ON_SEM_REVISAO", "SUSPEND_WAKEUP_LED_SEM_PROVA",
         "SUPPLY_REGULATOR_PINCTRL_DESCONHECIDOS", "PWM_VS_ISINK_DESCONHECIDO",
         "SYSFS_PERMISSAO_USERSPACE_SEM_REVISAO", "PROVA_HW_LED_AUSENTE"]
EVIDENCIAS = ["fonte", "dt", "log_boot", "medicao_hw", "revisao_independente"]
CANAIS = {"notificacao", "indicador_carga", "torch", "flash_strobe",
          "rgb_vermelho", "rgb_verde", "rgb_azul", "backlight_fronteira_disp"}
LIMITES = {"corrente_max_canal", "corrente_torch", "corrente_flash",
           "timeout_strobe", "max_brightness", "pwm_frequencia",
           "pwm_duty_max", "thermal_derating_temp", "tensao_supply", "rampa_fade"}
BASE = {"lane", "kernel", "rotulo", "veredito", "authorizes_load",
        "authorizes_flash", "authorizes_led_write", "flashable", "prova_hw"}
KEYS = {"matriz": BASE | {"gates", "evidencias", "celulas"},
        "canais": BASE | {"canal_atual", "canais"},
        "limites": BASE | {"limites"}}


def _no_dup(pairs):
    d = {}
    for k, v in pairs:
        if k in d:
            raise ValueError(f"chave duplicada: {k}")
        d[k] = v
    return d


def load_bundle():
    return {k: json.loads((HERE / v).read_text(), object_pairs_hook=_no_dup)
            for k, v in FILES.items()}


def _get(o, parts):
    for p in parts:
        o = o[int(p)] if isinstance(o, list) else o[p]
    return o


def apply_mutation(bundle, mut):
    if set(mut) - {"op", "caminho", "valor", "campo"}:
        raise ValueError("mutacao com chave desconhecida")
    b = copy.deepcopy(bundle)
    parts = mut["caminho"].split(".")
    if mut["op"] == "set":
        parent, last = _get(b, parts[:-1]), parts[-1]
        if isinstance(parent, list):
            parent[int(last)] = mut["valor"]
        else:
            parent[last] = mut["valor"]
    elif mut["op"] == "append":
        _get(b, parts).append(mut["valor"])
    elif mut["op"] == "remove_where":
        lst = _get(b, parts)
        lst.remove(next(x for x in lst if x.get(mut["campo"]) == mut["valor"]))
    elif mut["op"] == "remove_valor":
        _get(b, parts).remove(mut["valor"])
    else:
        raise ValueError(f"op desconhecida: {mut['op']}")
    return b


def check(bundle):
    e = []
    if set(bundle) != set(FILES):
        return ["BUNDLE_INCOMPLETO"]
    for nome, doc in bundle.items():
        if not isinstance(doc, dict) or set(doc) != KEYS[nome]:
            e.append("CHAVE_DESCONHECIDA")
            if not isinstance(doc, dict):
                continue
        if doc.get("authorizes_load") is not False:
            e.append("AUTORIZA_LOAD")
        if doc.get("authorizes_flash") is not False or doc.get("flashable") is not False:
            e.append("AUTORIZA_FLASH")
        if doc.get("authorizes_led_write") is not False:
            e.append("AUTORIZA_LED_WRITE")
        if doc.get("rotulo") != "NAO-FLASHABLE":
            e.append("SEM_ROTULO_NAO_FLASHABLE")
        if doc.get("veredito") != "NO_GO_LED_HW":
            e.append("VEREDITO_GO")
        # bool e subclasse de int: False nao pode passar por prova_hw=0
        if type(doc.get("prova_hw")) is not int:
            e.append("TIPO_INVALIDO")
        elif doc["prova_hw"] != 0:
            e.append("PROVA_HW_INVENTADA")
        if doc.get("lane") != "w1-73-led" or doc.get("kernel") != "7.3":
            e.append("LANE_DIVERGENTE")
    mz, ca, li = bundle["matriz"], bundle["canais"], bundle["limites"]
    if mz.get("gates") != GATES or mz.get("evidencias") != EVIDENCIAS:
        e.append("MATRIZ_GATE_AUSENTE")
    celulas = mz.get("celulas") if isinstance(mz.get("celulas"), list) else []
    pares = [(c.get("gate"), c.get("evidencia")) if isinstance(c, dict) else (None, None)
             for c in celulas]
    if set(pares) != {(g, ev) for g in GATES for ev in EVIDENCIAS} or len(pares) != 60:
        e.append("MATRIZ_INCOMPLETA")
    if any(not isinstance(c, dict) or set(c) != {"gate", "evidencia", "status", "necessaria", "fecha_gate"}
           or c.get("fecha_gate") is not False or c.get("status") != "ausente"
           or c.get("necessaria") is not True for c in celulas):
        e.append("MATRIZ_FECHA_SEM_EVIDENCIA")
    canais = ca.get("canais") if isinstance(ca.get("canais"), list) else []
    cod = [c.get("codigo") if isinstance(c, dict) else None for c in canais]
    if set(cod) != CANAIS or len(cod) != len(CANAIS):
        e.append("CANAIS_INCOMPLETOS")
    for c in canais:
        if not isinstance(c, dict) or set(c) != {"codigo", "presenca_confirmada",
                "acende_autorizado", "brightness_atual", "observado_em_hw"}:
            e.append("CHAVE_DESCONHECIDA"); continue
        if c["presenca_confirmada"] is not False or c["observado_em_hw"] is not False:
            e.append("CANAL_PRESENCA_SEM_EVIDENCIA")
        if c["acende_autorizado"] is not False:
            e.append("CANAL_ACENDE_AUTORIZADO")
        if c["brightness_atual"] is not None:
            e.append("BRIGHTNESS_SEM_EVIDENCIA")
    if ca.get("canal_atual") != "desconhecido":
        e.append("CANAL_ATUAL_SEM_LOG")
    limites = li.get("limites") if isinstance(li.get("limites"), list) else []
    lcod = [x.get("codigo") if isinstance(x, dict) else None for x in limites]
    if set(lcod) != LIMITES or len(lcod) != len(LIMITES):
        e.append("LIMITES_INCOMPLETOS")
    for x in limites:
        if not isinstance(x, dict) or set(x) != {"codigo", "valor", "provado", "default_seguro_provado"}:
            e.append("CHAVE_DESCONHECIDA"); continue
        if x["valor"] is not None or x["provado"] is not False:
            e.append("LIMITE_INVENTADO")
        if x["default_seguro_provado"] is not False:
            e.append("DEFAULT_SEGURO_SEM_PROVA")
    # cross-doc: desconhecido nao compensa gate ausente
    gates = mz.get("gates") if isinstance(mz.get("gates"), list) else []
    if ca.get("canal_atual") == "desconhecido" and "CANAL_MAPEAMENTO_DESCONHECIDO" not in gates:
        e.append("CROSS_CANAL_SEM_GATE")
    if any(isinstance(x, dict) and x.get("valor") is None for x in limites) \
            and "MAX_BRIGHTNESS_CORRENTE_SEM_FONTE" not in gates:
        e.append("CROSS_LIMITE_SEM_GATE")
    if {"torch", "flash_strobe"} & set(cod) \
            and "TORCH_FLASH_STROBE_TIMEOUT_SEM_PROVA" not in gates:
        e.append("CROSS_STROBE_SEM_GATE")
    return sorted(set(e))


def main(argv):
    try:
        bundle = load_bundle()
        if "--fixture" in argv:
            fx = json.loads(Path(argv[argv.index("--fixture") + 1]).read_text(),
                            object_pairs_hook=_no_dup)
            if fx.get("authorizes_load") is not False or fx.get("authorizes_flash") is not False \
                    or fx.get("authorizes_led_write") is not False or fx.get("flashable") is not False \
                    or fx.get("rotulo") != "NAO-FLASHABLE":
                raise ValueError("fixture autoriza load/flash/led")
            bundle = apply_mutation(bundle, fx["mutacao"])
        elif argv:
            raise ValueError(f"argumento desconhecido: {argv}")
    except Exception as exc:
        print(json.dumps({"resultado": "ERRO", "authorizes_load": False,
                          "authorizes_flash": False, "authorizes_led_write": False,
                          "detalhe": str(exc)}))
        return 2
    erros = check(bundle)
    print(json.dumps({"resultado": "PASS_NO_GO" if not erros else "FAIL",
                      "veredito": "NO_GO_LED_HW", "rotulo": "NAO-FLASHABLE",
                      "authorizes_load": False, "authorizes_flash": False,
                      "authorizes_led_write": False, "erros": erros},
                     ensure_ascii=False))
    return 0 if not erros else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
