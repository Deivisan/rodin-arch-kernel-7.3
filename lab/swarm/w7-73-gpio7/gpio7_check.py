#!/usr/bin/env python3
"""Checker fail-closed de trace temporal de INT presa (w7-73-gpio7).

NAO-FLASHABLE, HW=0, authorizes=false. Eixo novo frente as lanes
anteriores: w1-73-gpio cobre contrato linha<->consumidor (gpiod) e
w1-73-pinctrl cobre estados x config eletrica; aqui o eixo e o tempo
-- amostras de nivel, maquina mask/ack/unmask e veredito recalculado
(stuck-low/idle-high/pulsing/indeterminate). Premissa: GPIO9 INT do
touch presa em low no 6.6; no 7.3, HW=0, descritor sintetico, zero
toggle/reset/drive de GPIO. Qualquer duvida => FAIL.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gpio7_model as model  # noqa: E402

TOP = {"lane", "kernel", "flashable", "authorizes", "hw_evidence",
       "subject", "thresholds", "samples", "events", "claimed",
       "actions_taken"}
SUBJECT_KEYS = {"gpio", "role", "observed_6_6", "active_low"}
THRESH_KEYS = {"min_samples", "min_window_ms", "max_gap_ms"}
SAMPLE_KEYS = {"t_ms", "level"}
EVENT_KEYS = {"t_ms", "kind"}
CLAIMED_KEYS = {"verdict", "remediation", "transitions", "low_samples",
                "high_samples", "duration_ms", "final_masked"}
MAX_T_MS = 86_400_000


def is_int(x):
    return type(x) is int  # bool rejeitado


def exact_keys(obj, keys, label, errs):
    if type(obj) is not dict or set(obj) != keys:
        errs.append(f"{label}: chaves devem ser exatamente {sorted(keys)}")
        return False
    return True


def check(doc):
    errs = []
    if type(doc) is not dict or not doc:
        return ["documento vazio ou nao-objeto"]
    if not exact_keys(doc, TOP, "topo", errs):
        return errs
    if doc["lane"] != "w7-73-gpio7":
        errs.append("lane != w7-73-gpio7")
    if doc["kernel"] != "7.3":
        errs.append("kernel != 7.3")
    if doc["flashable"] is not False:
        errs.append("flashable deve ser false (bool)")
    if doc["authorizes"] is not False:
        errs.append("authorizes deve ser false (bool)")
    if not is_int(doc["hw_evidence"]) or doc["hw_evidence"] != 0:
        errs.append("hw_evidence deve ser inteiro 0")
    if doc["actions_taken"] != []:
        errs.append("actions_taken deve ser [] (zero toggle/reset/drive)")

    subj = doc["subject"]
    active_low = True
    if exact_keys(subj, SUBJECT_KEYS, "subject", errs):
        if not is_int(subj["gpio"]) or subj["gpio"] != 9:
            errs.append("subject.gpio deve ser inteiro 9 (INT touch)")
        if subj["role"] != "touch-int":
            errs.append("subject.role deve ser touch-int")
        if subj["observed_6_6"] != "stuck-low":
            errs.append("subject.observed_6_6 deve ser stuck-low")
        if type(subj["active_low"]) is not bool:
            errs.append("subject.active_low deve ser bool (declarado)")
        else:
            active_low = subj["active_low"]
    asserted = 0 if active_low else 1

    th = doc["thresholds"]
    th_ok = exact_keys(th, THRESH_KEYS, "thresholds", errs)
    if th_ok:
        # Pisos anti-gaming: afrouxar limiar p/ forjar stuck reprova.
        if not is_int(th["min_samples"]) or not 5 <= th["min_samples"] <= 64:
            errs.append("min_samples inteiro em [5,64]")
            th_ok = False
        if not is_int(th["min_window_ms"]) or not 100 <= th["min_window_ms"] <= 10_000:
            errs.append("min_window_ms inteiro em [100,10000]")
            th_ok = False
        if not is_int(th["max_gap_ms"]) or not 10 <= th["max_gap_ms"] <= 1_000:
            errs.append("max_gap_ms inteiro em [10,1000]")
            th_ok = False
        if th_ok and th["max_gap_ms"] > th["min_window_ms"]:
            errs.append("max_gap_ms nao pode exceder min_window_ms")
            th_ok = False

    samples = doc["samples"]
    samples_ok = True
    if type(samples) is not list or not 1 <= len(samples) <= 512:
        errs.append("samples: lista de 1..512 amostras")
        samples, samples_ok = [], False
    prev_t = None
    for s in samples:
        if not exact_keys(s, SAMPLE_KEYS, "sample", errs):
            samples_ok = False
            continue
        if not is_int(s["t_ms"]) or not 0 <= s["t_ms"] <= MAX_T_MS:
            errs.append(f"sample t_ms inteiro em [0,{MAX_T_MS}]: {s['t_ms']!r}")
            samples_ok = False
        elif prev_t is not None and s["t_ms"] <= prev_t:
            errs.append("samples: t_ms estritamente crescente")
            samples_ok = False
        else:
            prev_t = s["t_ms"]
        if not is_int(s["level"]) or s["level"] not in (0, 1):
            errs.append(f"sample level inteiro 0/1: {s['level']!r}")
            samples_ok = False

    # --- maquina de eventos: edge -> mask -> ack -> unmask (sem toggle)
    events = doc["events"]
    if type(events) is not list or len(events) > 512:
        errs.append("events: lista de ate 512 eventos")
        events = []
    transition_at = {}
    if samples_ok:
        for a, b in zip(samples, samples[1:]):
            if a["level"] != b["level"]:
                transition_at[b["t_ms"]] = b["level"]
    level_at = {}
    if samples_ok:
        for s in samples:
            level_at[s["t_ms"]] = s["level"]

    def level_by(t):
        """Nivel da ultima amostra em <= t (None se antes da janela)."""
        cur = None
        for s in samples:
            if s["t_ms"] <= t:
                cur = s["level"]
            else:
                break
        return cur

    masked, pending, prev_et = False, False, None
    for ev in events:
        if not exact_keys(ev, EVENT_KEYS, "event", errs):
            continue
        t, kind = ev["t_ms"], ev["kind"]
        if not is_int(t) or not 0 <= t <= MAX_T_MS:
            errs.append(f"event t_ms inteiro em [0,{MAX_T_MS}]: {t!r}")
            continue
        if prev_et is not None and t < prev_et:
            errs.append("events: t_ms nao-decrescente")
        prev_et = t
        if samples_ok and not samples[0]["t_ms"] <= t <= samples[-1]["t_ms"]:
            errs.append(f"event t_ms={t} fora da janela de amostras")
        if kind not in model.EVENT_KINDS:
            errs.append(f"event kind proibido/desconhecido: {kind!r} "
                        "(toggle/reset/drive nao existem nesta lane)")
            continue
        if kind == "edge":
            if t not in transition_at:
                errs.append(f"edge em t_ms={t} sem transicao de nivel")
            if pending:
                errs.append("edge com edge anterior ainda sem ack")
            pending = True
        elif kind == "mask":
            if masked:
                errs.append("mask ja mascarado")
            masked = True
        elif kind == "ack":
            if not masked:
                errs.append("ack exige IRQ mascarada antes")
            if not pending:
                errs.append("ack sem edge pendente")
            pending = False
        elif kind == "unmask":
            if not masked:
                errs.append("unmask sem mask previo")
            if pending:
                errs.append("unmask com edge pendente sem ack")
            if level_by(t) == asserted:
                errs.append("unmask com linha ainda assertada "
                            "(re-disparo garantido: manter mascarada)")
            masked = False
    if pending:
        errs.append("trace termina com edge pendente sem ack")

    # --- veredito/estatisticas recalculados, nunca confiados
    claimed = doc["claimed"]
    if exact_keys(claimed, CLAIMED_KEYS, "claimed", errs):
        if type(claimed["final_masked"]) is not bool:
            errs.append("claimed.final_masked deve ser bool")
        elif claimed["final_masked"] is not masked:
            errs.append(f"final_masked={claimed['final_masked']} != "
                        f"maquina de eventos ({masked})")
        if samples_ok and th_ok:
            verdict, st = model.classify(samples, th)
            if claimed["verdict"] != verdict:
                errs.append(f"verdict {claimed['verdict']!r} != "
                            f"recalculado {verdict!r}")
            want_rem = model.REMEDIATION[verdict]
            if claimed["remediation"] != want_rem:
                errs.append(f"remediation {claimed['remediation']!r} != "
                            f"{want_rem!r} para {verdict}")
            for key in ("transitions", "low_samples", "high_samples",
                        "duration_ms"):
                if not is_int(claimed[key]) or claimed[key] != st[key]:
                    errs.append(f"claimed.{key}={claimed[key]!r} != "
                                f"recalculado {st[key]}")
            if verdict == "stuck-low" and not masked:
                errs.append("stuck-low exige terminar mascarada "
                            "(quarentena, sem unmask)")
    return errs


def main(argv):
    if len(argv) != 2:
        print("uso: gpio7_check.py <descritor.json>")
        return 2
    try:
        with open(argv[1], encoding="utf-8") as fh:
            doc = json.load(fh)
    except (OSError, ValueError) as exc:
        print(f"FAIL leitura: {exc}")
        return 2
    errs = check(doc)
    if errs:
        for e in errs:
            print(f"FAIL {e}")
        return 1
    print("PASS trace GPIO9 consistente (NAO-FLASHABLE, HW=0, "
          "authorizes=false)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
