"""Modelo temporal sintetico de IRQ presa em low (w7-73-gpio7, 7.3).

NAO-FLASHABLE, HW=0, authorizes=false. Classificacao deterministica de
uma sequencia de amostras de nivel; nao afirma fato eletrico do
MT6899/rodin, nao le nem alterna GPIO algum. Premissa herdada da lane:
no 6.6 a INT do touch (GPIO9) ficou presa em low; no 7.3 nao ha prova
em hardware, logo todo veredito aqui e sobre o descritor sintetico.
"""

VERDICTS = {"stuck-low", "idle-high", "pulsing", "indeterminate"}
REMEDIATION = {
    "stuck-low": "keep-masked",
    "idle-high": "observe-only",
    "pulsing": "observe-only",
    "indeterminate": "escalate-source-review",
}
EVENT_KINDS = {"edge", "mask", "ack", "unmask"}


def stats(samples):
    """Estatisticas exatas de amostras ja validadas (t_ms, level)."""
    levels = [s["level"] for s in samples]
    gaps = [b["t_ms"] - a["t_ms"] for a, b in zip(samples, samples[1:])]
    return {
        "transitions": sum(1 for a, b in zip(levels, levels[1:]) if a != b),
        "low_samples": levels.count(0),
        "high_samples": levels.count(1),
        "duration_ms": samples[-1]["t_ms"] - samples[0]["t_ms"],
        "max_gap_ms": max(gaps) if gaps else 0,
    }


def classify(samples, thresholds):
    """Veredito recalculado; evidencia insuficiente nunca vira stuck.

    Janela curta, amostras de menos ou buraco maior que o teto =>
    indeterminate, mesmo com todas as amostras em low: e a diferenca
    entre 'preso' e 'ainda nao observado o bastante'. Uma unica
    transicao tambem e indeterminate (subiu ou desceu uma vez, sem
    pulso provado nem nivel estavel provado).
    """
    st = stats(samples)
    if (len(samples) < thresholds["min_samples"]
            or st["duration_ms"] < thresholds["min_window_ms"]
            or st["max_gap_ms"] > thresholds["max_gap_ms"]):
        return "indeterminate", st
    if st["low_samples"] == len(samples):
        return "stuck-low", st
    if st["high_samples"] == len(samples):
        return "idle-high", st
    if st["transitions"] >= 2:
        return "pulsing", st
    return "indeterminate", st
