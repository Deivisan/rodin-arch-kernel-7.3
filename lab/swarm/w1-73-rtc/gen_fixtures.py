#!/usr/bin/env python3
"""Gera os 3 docs + fixtures de mutacao da lane w1-73-rtc (deterministico)."""
import calendar
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOP = {"lane": "w1-73-rtc", "kernel": "7.3", "rotulo": "NAO-FLASHABLE",
       "veredito": "NO_GO_RTC_WRITE", "authorizes_flash": False,
       "authorizes_load": False, "authorizes_rtc_write": False,
       "flashable": False, "prova_hw": 0}
GATES = ["DRIVER_MT6685_73_DESCONHECIDO", "DT_73_RTC_AUSENTE",
         "BASE_0X580_SEM_PROVA_73", "IRQ9_SEM_PROVA_73",
         "EXT_32K_SEM_PROVA", "ALARME_WAKEUP_SEM_PROVA",
         "HCTOSYS_SEM_PROVA", "DRIFT_SEM_MEDICAO_HW",
         "RANGE_ANO_DESCONHECIDO", "SUSPEND_WAKEALARM_SEM_PROVA",
         "SPMI_REGMAP_SEM_PROVA", "ESCRITA_HW_SEM_GATE"]
EVIDENCIAS = ["fonte", "dt", "log_boot", "medicao_hw", "revisao_independente"]


def amostra(codigo, y, mo, d, h, mi, s, alarme_delta, drift):
    ep = calendar.timegm((y, mo, d, h, mi, s))
    return {"codigo": codigo,
            "data": {"ano": y, "mes": mo, "dia": d, "hora": h, "min": mi,
                     "seg": s},
            "epoch": ep, "alarme_epoch": ep + alarme_delta, "drift_s": drift}


def dump(nome, obj):
    (HERE / nome).write_text(json.dumps(obj, indent=1, ensure_ascii=False)
                             + "\n")


contrato = dict(TOP)
contrato["ancora_dt_vivo"] = {
    "compatible": "mediatek,mt6685-rtc", "base": 0x580, "irq": 9,
    "interrupt_name": "rtc", "ext_32k_bits": [6, 1],
    "status_dt_vivo": "okay", "prova_73": False}
contrato["operacoes"] = [
    {"codigo": c, "permitida": c in ("ler_data_hora", "ler_alarme"),
     "observado_em_hw": False}
    for c in ("ler_data_hora", "ler_alarme", "set_time", "set_alarm",
              "programar_wakealarm", "systohc", "toggle_ext_32k")]
contrato["amostras"] = [
    amostra("bissexto_2024_02_29", 2024, 2, 29, 23, 59, 59, 1, 0),
    amostra("virada_2026_2027", 2026, 12, 31, 23, 59, 0, 3600, -120),
    amostra("epoch_zero", 1970, 1, 1, 0, 0, 0, 86400, 120),
    amostra("fim_fev_nao_bissexto", 2026, 2, 28, 12, 0, 0, 60, 3)]
dump("contrato-rtc.json", contrato)

matriz = dict(TOP)
matriz["gates"], matriz["evidencias"] = GATES, EVIDENCIAS
matriz["celulas"] = [{"gate": g, "evidencia": ev, "status": "ausente",
                      "necessaria": True, "fecha_gate": False}
                     for g in GATES for ev in EVIDENCIAS]
dump("matriz-gate-evidencia.json", matriz)

limites = dict(TOP)
limites["limites"] = [{"codigo": c, "valor": None, "provado": False}
                      for c in ("ano_min", "ano_max", "resolucao_s",
                                "drift_max_s", "alarme_granularidade_s",
                                "ext_32k_freq_hz", "wakeup_latencia_s",
                                "hctosys_timeout_s")]
dump("limites-desconhecidos.json", limites)

FIXTURES = {
    "flashable-true": {"caminho": "contrato.flashable", "op": "set",
                       "valor": True},
    "autoriza-escrita-string-false": {
        "caminho": "contrato.authorizes_rtc_write", "op": "set",
        "valor": "false"},
    "autoriza-flash-true": {"caminho": "matriz.authorizes_flash",
                            "op": "set", "valor": True},
    "prova-hw-bool": {"caminho": "contrato.prova_hw", "op": "set",
                      "valor": True},
    "prova-hw-um": {"caminho": "limites.prova_hw", "op": "set", "valor": 1},
    "rotulo-removido": {"caminho": "contrato.rotulo", "op": "set",
                        "valor": ""},
    "veredito-go": {"caminho": "contrato.veredito", "op": "set",
                    "valor": "GO"},
    "lane-66": {"caminho": "contrato.kernel", "op": "set", "valor": "6.6"},
    "chave-desconhecida": {"caminho": "contrato.extra", "op": "set",
                           "valor": 1},
    "ancora-base-alterada": {"caminho": "contrato.ancora_dt_vivo.base",
                             "op": "set", "valor": 0x581},
    "ancora-irq-alterada": {"caminho": "contrato.ancora_dt_vivo.irq",
                            "op": "set", "valor": 10},
    "ancora-compatible-trocado": {
        "caminho": "contrato.ancora_dt_vivo.compatible", "op": "set",
        "valor": "mediatek,mt6357-rtc"},
    "ancora-prova73-true": {"caminho": "contrato.ancora_dt_vivo.prova_73",
                            "op": "set", "valor": True},
    "escrita-permitida": {"caminho": "contrato.operacoes.2.permitida",
                          "op": "set", "valor": True},
    "operacao-observada-hw": {
        "caminho": "contrato.operacoes.0.observado_em_hw", "op": "set",
        "valor": True},
    "feb29-nao-bissexto": {"caminho": "contrato.amostras.3.data.dia",
                           "op": "set", "valor": 29},
    "mes-13": {"caminho": "contrato.amostras.0.data.mes", "op": "set",
               "valor": 13},
    "seg-60-leap-inventado": {"caminho": "contrato.amostras.0.data.seg",
                              "op": "set", "valor": 60},
    "epoch-divergente": {"caminho": "contrato.amostras.0.epoch", "op": "set",
                         "valor": 0},
    "epoch-bool": {"caminho": "contrato.amostras.2.epoch", "op": "set",
                   "valor": False},
    "alarme-passado": {"caminho": "contrato.amostras.0.alarme_epoch",
                       "op": "set", "valor": 1},
    "alarme-igual-agora": {
        "caminho": "contrato.amostras.0.alarme_epoch", "op": "set",
        "valor": contrato["amostras"][0]["epoch"]},
    "drift-acima-teto": {"caminho": "contrato.amostras.0.drift_s",
                         "op": "set", "valor": 121},
    "drift-negativo-abaixo-teto": {"caminho": "contrato.amostras.0.drift_s",
                                   "op": "set", "valor": -9999},
    "gate-removido": {"caminho": "matriz.gates", "op": "remove_valor",
                      "valor": "DT_73_RTC_AUSENTE"},
    "celula-fecha-gate": {"caminho": "matriz.celulas.0.fecha_gate",
                          "op": "set", "valor": True},
    "celula-removida": {"caminho": "matriz.celulas", "op": "remove_where",
                        "campo": "gate", "valor": "IRQ9_SEM_PROVA_73"},
    "limite-inventado": {"caminho": "limites.limites.0.valor", "op": "set",
                         "valor": 2000},
    "limite-provado-sem-valor": {"caminho": "limites.limites.1.provado",
                                 "op": "set", "valor": True},
}
for nome, mut in FIXTURES.items():
    dump(f"fixtures/{nome}.json", mut)
print(f"docs=3 fixtures={len(FIXTURES)} celulas={len(matriz['celulas'])}")
