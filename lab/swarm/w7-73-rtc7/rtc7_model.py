"""Modelo aritmetico puro de timebases (offline, sem HW).

CNTFRQ=13 MHz (brief da lane, NAO medido no rodin): 1 tick = 1000/13 ns
exato. Float e proibido aqui: toda conversao e racional inteiro, para o
erro de quantizacao (<1 tick) nao ser mascarado por arredondamento.
"""
CNTFRQ_HZ = 13_000_000
TICK_NS_NUM = 1000  # 1e9 ns/s / 13e6 ticks/s simplificado
TICK_NS_DEN = 13


def ticks_para_ns(ticks):
    """Retorna (ns_piso, resto) com ticks*1000 == ns_piso*13 + resto, 0<=resto<13."""
    total = ticks * TICK_NS_NUM
    return total // TICK_NS_DEN, total % TICK_NS_DEN


def erro_drift_ns(segundos, ppm):
    """Erro acumulado (ns, assinado) de um relogio com desvio de ppm.

    segundos*1e9*ppm/1e6 == segundos*1000*ppm, exato em inteiros.
    """
    return segundos * 1000 * ppm


def ticks_ate_wrap64(valor):
    return (1 << 64) - valor


def delta32(de, para):
    """Delta assinado modulo 2^32 em [-2^31, 2^31).

    Em exatamente meia-faixa (2^31) o sinal e ambiguo por construcao;
    o modelo devolve -2^31 e quem consome deve tratar como ambiguo.
    """
    d = (para - de) % (1 << 32)
    return d - (1 << 32) if d >= (1 << 31) else d
