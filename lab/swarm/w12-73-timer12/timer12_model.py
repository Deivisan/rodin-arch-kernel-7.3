"""timer12: desenho offline do clocksource arch-timer (CNTFRQ 13 MHz ref).

NAO-FLASHABLE, HW=0, authorizes=false. Aritmetica exata (Fraction/int),
sem float, sem acesso a HW, sem registro de clocksource real.
Eixo novo vs rtc7 (conversao/drift/wrap): aqui e o DESENHO do clocksource
-- mult/shift, max_delta, rating, contador, VDSO, PPI, clockevent.
"""
from fractions import Fraction

CNTFRQ_REF_HZ = 13_000_000          # referencia do brief, NAO medido no rodin
ALVO_MAXSEC = 3600                  # alvo de desenho: delta sem overflow >= 1 h
MASK_BITS = 64
TVAL_BITS = 32                      # visao assinada do comparador
RATING_PROPOSTO = 400               # proposta, nao provada p/ o inventario 7.3
MIN_DELTA_TICKS_PROPOSTO = 130      # 10 us: piso de desenho, latencia HW pendente

# PPI genericos do arch timer ARM (referencia arquitetural, nao DT do rodin).
PPI_REFERENCIA = (
    ("hyp-phys", 26),
    ("virt", 27),
    ("secure-phys", 29),
    ("nonsecure-phys", 30),
)

GATES = (
    "cntfrq-lido-hw-13mhz",
    "contador-cntvct-vs-cntpct-7.3",
    "mult-shift-confere-fonte-7.3",
    "rating-vs-inventario-clocksources",
    "vdso-acesso-el0-cntkctl",
    "ppi-dt-rodin-7.3",
    "clockevent-min-delta-latencia-hw",
    "contador-em-suspend",
    "watchdog-clocksource",
    "ok-explicito-registro-hw",
)

PROIBIDO = (
    "flash", "reboot", "escrita-ufs", "registro-clocksource-hw",
    "programar-comparador-hw", "rtcwake", "escrita-rtc",
)


def eh_int(v):
    """int estrito: bool nao e int (fail-closed)."""
    return type(v) is int


def mult_para_shift(hz, shift):
    """mult = round(1e9 * 2**shift / hz), exato, half-up deterministico."""
    if not eh_int(hz) or not eh_int(shift) or hz <= 0 or shift < 0:
        raise ValueError("hz/shift invalidos")
    exact = Fraction(10**9 << shift, hz)
    return (exact.numerator * 2 + exact.denominator) // (2 * exact.denominator)


def max_delta_cycles(mult):
    """Maior delta de ciclos sem overflow de 64 bits em cycles*mult."""
    if not eh_int(mult) or mult <= 0:
        raise ValueError("mult invalido")
    return (2**64 - 1) // mult


def escolher_shift(hz=CNTFRQ_REF_HZ, alvo_maxsec=ALVO_MAXSEC):
    """Maior shift com mult<2**32 e max_delta >= alvo_maxsec (desenho).

    Tradeoff: shift maior = erro de quantizacao menor, mas max_delta
    (janela sem overflow / sem leitura do watchdog) menor. A regra
    fixa o shift de forma unica e recomputavel.
    """
    melhor = None
    for shift in range(0, 40):
        mult = mult_para_shift(hz, shift)
        if mult >= 2**32:
            break
        if max_delta_cycles(mult) >= alvo_maxsec * hz:
            melhor = shift
    if melhor is None:
        raise ValueError("nenhum shift satisfaz o alvo")
    return melhor


def erro_ppb(hz, mult, shift):
    """Erro relativo de (mult/2**shift) ns/ciclo vs exato, em ppb (Fraction)."""
    aprox = Fraction(mult, 1 << shift)
    exato = Fraction(10**9, hz)
    return (aprox / exato - 1) * 10**9


def cyc2ns_exato_piso(cycles, hz=CNTFRQ_REF_HZ):
    if not eh_int(cycles) or cycles < 0:
        raise ValueError("cycles invalido")
    return cycles * 10**9 // hz


def cyc2ns_mult_shift(cycles, mult, shift):
    if not eh_int(cycles) or cycles < 0:
        raise ValueError("cycles invalido")
    return (cycles * mult) >> shift


def max_delta_clockevent_ticks():
    """Teto de desenho: delta cabe na visao assinada do TVAL (2**31-1).

    CVAL e 64 bits e alcanca mais longe, mas acima disso a leitura de
    TVAL vira negativa e o delta fica ambiguo p/ depuracao/oneshot.
    """
    return 2 ** (TVAL_BITS - 1) - 1


def exemplos_cyc2ns():
    shift = escolher_shift()
    mult = mult_para_shift(CNTFRQ_REF_HZ, shift)
    out = []
    for cycles in (0, 13, 13_000, 13_000_000, max_delta_clockevent_ticks()):
        exato = cyc2ns_exato_piso(cycles)
        ms = cyc2ns_mult_shift(cycles, mult, shift)
        out.append({
            "cycles": cycles,
            "ns_exato_piso": exato,
            "ns_mult_shift": ms,
            "diff_ns": ms - exato,
        })
    return out


def montar_spec():
    shift = escolher_shift()
    mult = mult_para_shift(CNTFRQ_REF_HZ, shift)
    err = erro_ppb(CNTFRQ_REF_HZ, mult, shift)
    mdc = max_delta_cycles(mult)
    max_ev = max_delta_clockevent_ticks()
    return {
        "schema": "w12-73-timer12/v1",
        "lane": "w12-73-timer12",
        "verdict": "NO_GO_CLOCKSOURCE_REGISTER",
        "nao_flashable": True,
        "authorizes": False,
        "authorizes_flash": False,
        "authorizes_hw_write": False,
        "prova_hw": 0,
        "hw": 0,
        "cntfrq": {
            "hz": CNTFRQ_REF_HZ,
            "fonte": "referencia-brief",
            "provado_hw": False,
            "divergencia": "fail-closed-sem-registro",
            "tick_ns_num": 1000,
            "tick_ns_den": 13,
            "ticks_por_us": 13,
            "ticks_por_ms": 13_000,
            "ticks_por_s": CNTFRQ_REF_HZ,
        },
        "clocksource": {
            "nome_proposto": "arch_sys_counter",
            "rating_proposto": RATING_PROPOSTO,
            "rating_provado": False,
            "mask_bits": MASK_BITS,
            "mult": mult,
            "shift": shift,
            "mult_regra": "round(1e9*2^shift/hz)",
            "shift_regra": "maior-shift-mult32-maxdelta>=alvo",
            "alvo_maxsec": ALVO_MAXSEC,
            "erro_ppb_num": err.numerator,
            "erro_ppb_den": err.denominator,
            "max_delta_cycles": mdc,
            "max_delta_s_piso": mdc // CNTFRQ_REF_HZ,
            "contador": "cntvct-vs-cntpct-pendente-7.3",
            "vdso": "pendente-acesso-el0",
            "watchdog": "pendente",
        },
        "clockevent": {
            "modo_proposto": "oneshot",
            "comparador": "cval-64bits",
            "tval_bits": TVAL_BITS,
            "min_delta_ticks_proposto": MIN_DELTA_TICKS_PROPOSTO,
            "min_delta_ns": MIN_DELTA_TICKS_PROPOSTO * 1000 // 13,
            "min_delta_provado": False,
            "max_delta_ticks": max_ev,
            "max_delta_ns_piso": cyc2ns_exato_piso(max_ev),
            "max_delta_s_piso": max_ev // CNTFRQ_REF_HZ,
        },
        "ppi_referencia": [
            {"nome": nome, "ppi": ppi, "provado_rodin": False}
            for nome, ppi in PPI_REFERENCIA
        ],
        "exemplos_cyc2ns": exemplos_cyc2ns(),
        "gates": [
            {"id": g, "status": "pendente", "fecha_offline": False}
            for g in GATES
        ],
        "proibido": list(PROIBIDO),
    }
