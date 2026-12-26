#!/usr/bin/env python3
"""Modelo puro haptics9 (offline, sem I/O, sem atuacao).

Limites sao QUARENTENA de politica offline, nao datasheet nem limite
provado do hardware rodin/MT6899 no 7.3: chip/atuador desconhecidos
(null honesto). Amplitude normalizada hipotetica em [0,1]; teto de
quarentena 0.5 e duracao maxima de quarentena 200 ms apenas delimitam
o que uma futura janela autorizada poderia sequer considerar.
Bool nunca passa por numero; NaN/inf/negativo sao rejeitados.
"""
import math

HAPTICS9_AMPLITUDE_QUARENTENA_MAX = 0.5
HAPTICS9_DURACAO_MS_QUARENTENA_MAX = 200
HAPTICS9_DURACAO_MS_MIN = 1
HAPTICS9_REPETICOES_QUARENTENA_MAX = 1
HAPTICS9_DUTY_CYCLE_QUARENTENA_MAX = 0.25


def _numero(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) \
        and math.isfinite(x)


def haptics9_clamp_amplitude(amplitude):
    """Clamp hipotetico para a quarentena; entrada invalida -> ValueError."""
    if not _numero(amplitude) or amplitude < 0 or amplitude > 1:
        raise ValueError("amplitude fora de [0,1] ou nao numerica")
    return min(float(amplitude), HAPTICS9_AMPLITUDE_QUARENTENA_MAX)


def haptics9_efeito_valido(amplitude, duracao_ms, repeticoes=1):
    """True somente dentro da quarentena; zero=off exige duracao 0."""
    if not _numero(amplitude) or amplitude < 0 or amplitude > 1:
        return False
    if isinstance(duracao_ms, bool) or not isinstance(duracao_ms, int):
        return False
    if isinstance(repeticoes, bool) or not isinstance(repeticoes, int):
        return False
    if repeticoes < 1 or repeticoes > HAPTICS9_REPETICOES_QUARENTENA_MAX:
        return False
    if amplitude == 0:
        return duracao_ms == 0
    if amplitude > HAPTICS9_AMPLITUDE_QUARENTENA_MAX:
        return False
    return HAPTICS9_DURACAO_MS_MIN <= duracao_ms \
        <= HAPTICS9_DURACAO_MS_QUARENTENA_MAX


def haptics9_exemplos_validos(exemplos):
    if not isinstance(exemplos, list) or len(exemplos) != 3:
        return False
    for ex in exemplos:
        if not isinstance(ex, dict) \
                or set(ex) != {"amplitude", "duracao_ms", "repeticoes"}:
            return False
        if not haptics9_efeito_valido(ex["amplitude"], ex["duracao_ms"],
                                      ex["repeticoes"]):
            return False
    amps = [ex["amplitude"] for ex in exemplos]
    return amps == sorted(amps) and amps[0] == 0
