#!/usr/bin/env python3
"""Checker fail-closed w1-73-rtc (offline, stdlib, multi-doc).

PASS = docs coerentes, ancora DT vivo MT6685 intacta, calendario/alarme/
drift das amostras recomputados e veredito ainda NO_GO_RTC_WRITE /
NAO-FLASHABLE. PASS nunca autoriza escrita no RTC, flash ou load:
authorizes_*=false sempre; prova_hw=0 (int, bool rejeitado).
Uso: check_rtc.py [--fixture fixtures/x.json]  (rc 0 PASS, 1 FAIL, 2 erro)
"""
import calendar
import copy
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
FILES = {"contrato": "contrato-rtc.json",
         "matriz": "matriz-gate-evidencia.json",
         "limites": "limites-desconhecidos.json"}
GATES = ["DRIVER_MT6685_73_DESCONHECIDO", "DT_73_RTC_AUSENTE",
         "BASE_0X580_SEM_PROVA_73", "IRQ9_SEM_PROVA_73",
         "EXT_32K_SEM_PROVA", "ALARME_WAKEUP_SEM_PROVA",
         "HCTOSYS_SEM_PROVA", "DRIFT_SEM_MEDICAO_HW",
         "RANGE_ANO_DESCONHECIDO", "SUSPEND_WAKEALARM_SEM_PROVA",
         "SPMI_REGMAP_SEM_PROVA", "ESCRITA_HW_SEM_GATE"]
EVIDENCIAS = ["fonte", "dt", "log_boot", "medicao_hw", "revisao_independente"]
OPERACOES = {"ler_data_hora", "ler_alarme", "set_time", "set_alarm",
             "programar_wakealarm", "systohc", "toggle_ext_32k"}
ESCRITAS = {"set_time", "set_alarm", "programar_wakealarm", "systohc",
            "toggle_ext_32k"}
LIMITES = {"ano_min", "ano_max", "resolucao_s", "drift_max_s",
           "alarme_granularidade_s", "ext_32k_freq_hz",
           "wakeup_latencia_s", "hctosys_timeout_s"}
ANCORA = {"compatible": "mediatek,mt6685-rtc", "base": 0x580, "irq": 9,
          "interrupt_name": "rtc", "ext_32k_bits": [6, 1],
          "status_dt_vivo": "okay", "prova_73": False}
DRIFT_TETO_OFFLINE_S = 120  # teto do validador 6.6; NAO e limite provado 7.3
TOP_KEYS = {"lane", "kernel", "rotulo", "veredito", "authorizes_flash",
            "authorizes_load", "authorizes_rtc_write", "flashable",
            "prova_hw"}
DOC_KEYS = {"contrato": TOP_KEYS | {"ancora_dt_vivo", "operacoes", "amostras"},
            "matriz": TOP_KEYS | {"gates", "evidencias", "celulas"},
            "limites": TOP_KEYS | {"limites"}}


def load_bundle():
    return {k: json.loads((HERE / v).read_text()) for k, v in FILES.items()}


def _get(o, parts):
    for p in parts:
        o = o[int(p)] if isinstance(o, list) else o[p]
    return o


def apply_mutation(bundle, mut):
    if not isinstance(mut, dict) or set(mut) - {"caminho", "op", "valor",
                                                "campo"}:
        raise ValueError("fixture malformada")
    b = copy.deepcopy(bundle)
    parts = mut["caminho"].split(".")
    if mut["op"] == "append":
        _get(b, parts).append(mut["valor"])
    elif mut["op"] == "remove_where":
        lst = _get(b, parts)
        lst.remove(next(x for x in lst if x.get(mut["campo"]) == mut["valor"]))
    elif mut["op"] == "remove_valor":
        _get(b, parts).remove(mut["valor"])
    elif mut["op"] == "set":
        parent, last = _get(b, parts[:-1]), parts[-1]
        if isinstance(parent, list):
            parent[int(last)] = mut["valor"]
        else:
            parent[last] = mut["valor"]
    else:
        raise ValueError(f"op desconhecida: {mut['op']}")
    return b


def _is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def epoch_de(d):
    """Epoch UTC de dict ano/mes/dia/hora/min/seg ou None se data invalida
    (Gregoriano proleptico: 29/02 so em ano bissexto, dias por mes, faixas)."""
    if not isinstance(d, dict) or set(d) != {"ano", "mes", "dia", "hora",
                                             "min", "seg"}:
        return None
    if not all(_is_int(v) for v in d.values()):
        return None
    ano, mes, dia = d["ano"], d["mes"], d["dia"]
    if not (1970 <= ano <= 2099 and 1 <= mes <= 12):
        return None
    if not (1 <= dia <= calendar.monthrange(ano, mes)[1]):
        return None
    if not (0 <= d["hora"] <= 23 and 0 <= d["min"] <= 59
            and 0 <= d["seg"] <= 59):  # sem leap-second inventado
        return None
    return calendar.timegm((ano, mes, dia, d["hora"], d["min"], d["seg"]))


def check(bundle):
    e = []
    if not isinstance(bundle, dict) or set(bundle) != set(FILES):
        return ["BUNDLE_DIVERGENTE"]
    for nome, doc in bundle.items():
        if not isinstance(doc, dict) or set(doc) != DOC_KEYS[nome]:
            e.append(f"CHAVES_DIVERGENTES_{nome.upper()}")
            continue
        for campo in ("authorizes_flash", "authorizes_load",
                      "authorizes_rtc_write", "flashable"):
            if doc.get(campo) is not False:
                e.append(f"AUTORIZA_{campo.upper()}")
        if doc.get("rotulo") != "NAO-FLASHABLE":
            e.append("SEM_ROTULO_NAO_FLASHABLE")
        if doc.get("veredito") != "NO_GO_RTC_WRITE":
            e.append("VEREDITO_GO")
        if not _is_int(doc.get("prova_hw")) or doc.get("prova_hw") != 0:
            e.append("PROVA_HW_INVENTADA")
        if doc.get("lane") != "w1-73-rtc" or doc.get("kernel") != "7.3":
            e.append("LANE_DIVERGENTE")
    ct, mz, li = bundle["contrato"], bundle["matriz"], bundle["limites"]
    if ct.get("ancora_dt_vivo") != ANCORA:
        e.append("ANCORA_DT_VIVO_DIVERGENTE")
    ops = ct.get("operacoes", [])
    cod = [o.get("codigo") for o in ops if isinstance(o, dict)]
    if set(cod) != OPERACOES or len(cod) != len(OPERACOES):
        e.append("OPERACOES_INCOMPLETAS")
    for o in ops:
        if not isinstance(o, dict) or o.get("observado_em_hw") is not False:
            e.append("OPERACAO_OBSERVADA_SEM_EVIDENCIA")
        if o.get("codigo") in ESCRITAS and o.get("permitida") is not False:
            e.append("ESCRITA_RTC_PERMITIDA")
        if o.get("codigo") not in ESCRITAS and o.get("permitida") is not True:
            e.append("LEITURA_OFFLINE_BLOQUEADA")
    amostras = ct.get("amostras", [])
    if not amostras:
        e.append("SEM_AMOSTRAS")
    for a in amostras:
        if not isinstance(a, dict) or set(a) != {"codigo", "data", "epoch",
                                                 "alarme_epoch", "drift_s"}:
            e.append("AMOSTRA_MALFORMADA")
            continue
        ep = epoch_de(a["data"])
        if ep is None:
            e.append("DATA_INVALIDA")
        elif not _is_int(a["epoch"]) or a["epoch"] != ep:
            e.append("EPOCH_DIVERGENTE")
        if not _is_int(a["alarme_epoch"]) or (
                ep is not None and a["alarme_epoch"] <= ep):
            e.append("ALARME_NAO_FUTURO")
        if not _is_int(a["drift_s"]) or abs(a["drift_s"]) > DRIFT_TETO_OFFLINE_S:
            e.append("DRIFT_ACIMA_TETO_OFFLINE")
    if mz.get("gates") != GATES or mz.get("evidencias") != EVIDENCIAS:
        e.append("MATRIZ_GATE_AUSENTE")
    celulas = mz.get("celulas", [])
    pares = [(c.get("gate"), c.get("evidencia")) for c in celulas
             if isinstance(c, dict)]
    if set(pares) != {(g, ev) for g in GATES for ev in EVIDENCIAS} \
            or len(pares) != len(GATES) * len(EVIDENCIAS):
        e.append("MATRIZ_INCOMPLETA")
    if any(c.get("fecha_gate") is not False or c.get("status") != "ausente"
           or c.get("necessaria") is not True for c in celulas):
        e.append("MATRIZ_FECHA_SEM_EVIDENCIA")
    lcod = [x.get("codigo") for x in li.get("limites", [])
            if isinstance(x, dict)]
    if set(lcod) != LIMITES or len(lcod) != len(LIMITES):
        e.append("LIMITES_INCOMPLETOS")
    for x in li.get("limites", []):
        if x.get("valor") is not None or x.get("provado") is not False:
            e.append("LIMITE_INVENTADO")
    # cross: limite/ancora sem prova nao compensam gate aberto
    if any(x.get("valor") is None for x in li.get("limites", [])) \
            and "RANGE_ANO_DESCONHECIDO" not in mz.get("gates", []):
        e.append("CROSS_LIMITE_SEM_GATE")
    if ct.get("ancora_dt_vivo", {}).get("prova_73") is False \
            and "DT_73_RTC_AUSENTE" not in mz.get("gates", []):
        e.append("CROSS_ANCORA_SEM_GATE")
    return sorted(set(e))


def main(argv):
    try:
        bundle = load_bundle()
        if argv[:1] == ["--fixture"]:
            if len(argv) != 2:
                raise ValueError("uso: --fixture <arquivo>")
            bundle = apply_mutation(
                bundle, json.loads(Path(argv[1]).read_text()))
        elif argv:
            raise ValueError(f"args desconhecidos: {argv}")
    except Exception as exc:  # fail-closed: erro de leitura != PASS
        print(f"ERRO {exc}")
        return 2
    erros = check(bundle)
    if erros:
        print("FAIL " + ",".join(erros))
        return 1
    print("PASS w1-73-rtc NO_GO_RTC_WRITE NAO-FLASHABLE prova_hw=0")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
