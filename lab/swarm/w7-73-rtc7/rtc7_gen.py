#!/usr/bin/env python3
"""Gera spec.json + fixtures negativas (>=12) de forma deterministica."""
import copy
import json
from pathlib import Path

from rtc7_check import GATES
from rtc7_model import delta32, erro_drift_ns, ticks_ate_wrap64, ticks_para_ns

HERE = Path(__file__).resolve().parent


def conv(i, ticks):
    ns, resto = ticks_para_ns(ticks)
    return {"id": i, "ticks": ticks, "ns_piso": ns, "resto": resto}


def spec():
    valor = (1 << 64) - 13_000_000
    return {
        "lane": "w7-73-rtc7", "status": "NAO-FLASHABLE", "hw": 0,
        "authorizes": False, "rtcwake_authorized": False,
        "rtc_write_authorized": False, "flash_authorized": False,
        "cntfrq_hz": 13_000_000, "cntfrq_provado_hw": False,
        "tick_ns": {"numerador": 1000, "denominador": 13},
        "conversoes": [conv("zero", 0), conv("um-tick", 1), conv("treze-ticks", 13),
                       conv("um-segundo", 13_000_000), conv("amostra", 123_456_789)],
        "drift": [
            {"id": "hora-20ppm", "segundos": 3600, "ppm": 20,
             "erro_ns": erro_drift_ns(3600, 20)},
            {"id": "dia-menos-50ppm", "segundos": 86400, "ppm": -50,
             "erro_ns": erro_drift_ns(86400, -50)},
            {"id": "minuto-0ppm", "segundos": 60, "ppm": 0, "erro_ns": 0},
            {"id": "semana-100ppm", "segundos": 604800, "ppm": 100,
             "erro_ns": erro_drift_ns(604800, 100)},
        ],
        "wrap64": {"largura_bits": 64, "valor_ticks": valor,
                   "ticks_ate_wrap": ticks_ate_wrap64(valor),
                   "segundos_ate_wrap_piso": ticks_ate_wrap64(valor) // 13_000_000},
        "delta32": [
            {"id": "cruza-wrap", "de": 0xFFFFFFF0, "para": 0x10,
             "delta": delta32(0xFFFFFFF0, 0x10)},
            {"id": "retrocede", "de": 10, "para": 5, "delta": delta32(10, 5)},
            {"id": "igual", "de": 42, "para": 42, "delta": 0},
        ],
        "relogios": [
            {"id": "suspend-600s", "monotonic_delta_s": 1000, "boottime_delta_s": 1600,
             "realtime_delta_s": 1602, "suspend_delta_s": 600, "discrepancia_s": 2},
            {"id": "sem-suspend", "monotonic_delta_s": 500, "boottime_delta_s": 500,
             "realtime_delta_s": 499, "suspend_delta_s": 0, "discrepancia_s": -1},
            {"id": "zero", "monotonic_delta_s": 0, "boottime_delta_s": 0,
             "realtime_delta_s": 0, "suspend_delta_s": 0, "discrepancia_s": 0},
        ],
        "gates": [{"id": g, "estado": "pendente", "authorizes": False} for g in GATES],
        "nao_prova": ["CNTFRQ real do rodin (13 MHz e brief, nao medido)",
                      "drift ppm real do RTC mt6685 ou do arch timer",
                      "contabilidade de suspend em HW",
                      "granularidade/quantizacao do alarme RTC",
                      "qualquer wake de deep ou escrita no RTC"],
        "proibido": ["rtcwake", "escrita-rtc", "flash", "reboot", "ufs",
                     "wakealarm", "systohc", "hctosys"],
    }


def negativas(base):
    def mut(fn):
        s = copy.deepcopy(base)
        fn(s)
        return s
    return {
        "fail-authorizes-true": mut(lambda s: s.update(authorizes=True)),
        "fail-authorizes-string-false": mut(lambda s: s.update(authorizes="false")),
        "fail-rtcwake-autorizado": mut(lambda s: s.update(rtcwake_authorized=True)),
        "fail-escrita-rtc-autorizada": mut(lambda s: s.update(rtc_write_authorized=True)),
        "fail-hw-bool": mut(lambda s: s.update(hw=False)),
        "fail-hw-um": mut(lambda s: s.update(hw=1)),
        "fail-status-flashable": mut(lambda s: s.update(status="FLASHABLE")),
        "fail-cntfrq-192mhz": mut(lambda s: s.update(cntfrq_hz=19_200_000)),
        "fail-cntfrq-provado": mut(lambda s: s.update(cntfrq_provado_hw=True)),
        "fail-tick-denominador": mut(lambda s: s["tick_ns"].update(denominador=12)),
        "fail-conversao-ns-mais-um": mut(lambda s: s["conversoes"][1].update(
            ns_piso=s["conversoes"][1]["ns_piso"] + 1)),
        "fail-conversao-resto": mut(lambda s: s["conversoes"][4].update(resto=0)),
        "fail-ticks-negativo": mut(lambda s: s["conversoes"][0].update(ticks=-1)),
        "fail-ticks-bool": mut(lambda s: s["conversoes"][0].update(ticks=True)),
        "fail-drift-erro": mut(lambda s: s["drift"][0].update(erro_ns=0)),
        "fail-wrap-ticks": mut(lambda s: s["wrap64"].update(ticks_ate_wrap=0)),
        "fail-delta32-sem-sinal": mut(lambda s: s["delta32"][1].update(delta=4294967291)),
        "fail-suspend-conta": mut(lambda s: s["relogios"][0].update(suspend_delta_s=0)),
        "fail-boottime-menor": mut(lambda s: s["relogios"][1].update(
            boottime_delta_s=400, suspend_delta_s=-100, discrepancia_s=99)),
        "fail-discrepancia": mut(lambda s: s["relogios"][0].update(discrepancia_s=0)),
        "fail-gate-aberto": mut(lambda s: s["gates"][0].update(estado="aberto")),
        "fail-gate-authorizes": mut(lambda s: s["gates"][5].update(authorizes=True)),
        "fail-chave-extra": mut(lambda s: s.update(extra=1)),
        "fail-proibido-sem-rtcwake": mut(lambda s: s.update(
            proibido=[p for p in s["proibido"] if p != "rtcwake"])),
    }


def main():
    base = spec()
    (HERE / "spec.json").write_text(json.dumps(base, indent=1) + "\n", encoding="utf-8")
    fx = HERE / "fixtures"
    fx.mkdir(exist_ok=True)
    for nome, s in negativas(base).items():
        (fx / f"{nome}.json").write_text(json.dumps(s, indent=1) + "\n", encoding="utf-8")
    print(f"spec + {len(negativas(base))} fixtures negativas")


if __name__ == "__main__":
    main()
