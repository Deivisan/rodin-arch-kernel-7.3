"""Modelo puro pwm9 (offline, sem I/O): periodo/duty e conflito.

Desconhecido nunca vira numero nem autoriza: None levanta ValueError,
bool/str levantam TypeError (bool nao passa por numero), e conflito
com controller/canal desconhecido e tratado como possivel.
"""


def _numero(v, nome):
    if isinstance(v, bool) or isinstance(v, str):
        raise TypeError(f"{nome}: bool/str nao e numero")
    if v is None:
        raise ValueError(f"{nome}: desconhecido (null), nao provado")
    if not isinstance(v, (int, float)):
        raise TypeError(f"{nome}: tipo invalido")
    return v


def pwm9_duty_pct(periodo_ns, duty_ns):
    """Duty em % apenas com periodo/duty provados e coerentes."""
    p = _numero(periodo_ns, "periodo_ns")
    d = _numero(duty_ns, "duty_ns")
    if p <= 0:
        raise ValueError("periodo_ns deve ser > 0")
    if d < 0 or d > p:
        raise ValueError("duty_ns fora de [0, periodo_ns]")
    return d / p * 100.0


def pwm9_periodo_ns_de_frequencia(frequencia_hz):
    f = _numero(frequencia_hz, "frequencia_hz")
    if f <= 0:
        raise ValueError("frequencia_hz deve ser > 0")
    return 1_000_000_000.0 / f


def pwm9_conflito_possivel(a, b):
    """True salvo controllers conhecidos e distintos (fail-closed).

    Mesmo controller (mesmo canal ou nao) pode compartilhar clock,
    registrador de periodo ou mux; desconhecido tambem pode.
    """
    for c in (a, b):
        if not isinstance(c, dict):
            raise TypeError("consumidor deve ser dict")
    ca, cb = a.get("controller_73"), b.get("controller_73")
    if not ca or not cb or ca == "desconhecido" or cb == "desconhecido":
        return True
    return ca == cb


def pwm9_decisao_compartilhar(a, b):
    """Nunca autoriza escrita/compartilhamento nesta lane."""
    return {"authorizes": False, "authorizes_pwm_write": False,
            "conflito_possivel": pwm9_conflito_possivel(a, b),
            "veredito": "NO_GO_PWM9_SHARING_HW", "prova_hw": 0}


def pwm9_estado_valido(estado):
    return estado == {"controller": "desconhecido", "canal": None,
                      "periodo_ns": None, "duty_ns": None, "duty_pct": None,
                      "frequencia_hz": None, "polaridade": "desconhecida",
                      "compartilhamento": "desconhecido",
                      "dono_atual": "desconhecido"}
