"""Modelo puro (sem I/O) de desenho de LED triggers, rodin/MT6899, 7.3.

Desenho offline apenas: nenhuma funcao aqui ativa trigger, escreve
brightness ou autoriza hardware. Escala 6000/16383 e so referencia 6.6.
"""

LEDTRIG11_TRANSICOES = {
    "unbound": ("bound_inactive",),
    "bound_inactive": ("active", "unbound", "removed"),
    "active": ("bound_inactive", "suspended", "removed"),
    "suspended": ("active", "bound_inactive", "removed"),
    "removed": (),
}
LEDTRIG11_PRIORIDADE = {
    "panic": 100, "charging": 80, "full": 79, "rfkill-any": 70,
    "transient": 60, "pattern": 55, "timer": 50, "heartbeat": 40,
    "netdev": 35, "disk-activity": 30, "cpu": 25, "gpio": 20,
    "default-on": 10, "none": 0,
}
# Trigger generico nunca dirige torch/flash: strobe tem timeout/corrente
# proprios (lane w1) e fica fora deste desenho.
LEDTRIG11_EXCLUIDOS_TORCH_FLASH = ("torch", "flash", "strobe")


def _int_estrito(v, nome):
    if isinstance(v, bool) or not isinstance(v, int):
        raise TypeError(f"{nome}: int estrito, bool nao passa")
    return v


def ledtrig11_razao_ref(numerador, denominador):
    """Razao da referencia 6.6; nao prova escala nem teto no 7.3."""
    _int_estrito(numerador, "numerador")
    _int_estrito(denominador, "denominador")
    if denominador <= 0 or not 0 <= numerador <= denominador:
        raise ValueError("razao fora de 0..1")
    return round(numerador / denominador, 6)


def ledtrig11_transicao_valida(de, para):
    if not isinstance(de, str) or not isinstance(para, str):
        raise TypeError("estados devem ser str")
    return para in LEDTRIG11_TRANSICOES.get(de, ())


def ledtrig11_timer_estrutural(delay_on_ms, delay_off_ms):
    """Estrutura do timer; limites reais do 7.3 seguem desconhecidos."""
    _int_estrito(delay_on_ms, "delay_on_ms")
    _int_estrito(delay_off_ms, "delay_off_ms")
    return delay_on_ms > 0 and delay_off_ms > 0


def ledtrig11_pattern_estrutural(tuplas):
    """Tuplas [brightness_pct, duracao_ms] do desenho; sem teto HW."""
    if not isinstance(tuplas, list) or len(tuplas) < 2:
        return False
    for t in tuplas:
        if not isinstance(t, list) or len(t) != 2:
            return False
        brilho, duracao = t
        if isinstance(brilho, bool) or isinstance(duracao, bool):
            return False
        if not isinstance(brilho, int) or not isinstance(duracao, int):
            return False
        if not 0 <= brilho <= 100 or duracao <= 0:
            return False
    return any(t[0] == 0 for t in tuplas) and any(t[0] > 0 for t in tuplas)


def ledtrig11_arbitrar(candidatos):
    """Vencedor hipotetico por prioridade; nao ativa nada (authorizes=False)."""
    if not isinstance(candidatos, list) or not candidatos:
        raise ValueError("candidatos vazio")
    for c in candidatos:
        if c not in LEDTRIG11_PRIORIDADE:
            raise ValueError(f"trigger fora do catalogo: {c!r}")
    if len(set(candidatos)) != len(candidatos):
        raise ValueError("candidato duplicado")
    vencedor = max(candidatos, key=lambda c: LEDTRIG11_PRIORIDADE[c])
    return {"vencedor_desenho": vencedor, "authorizes": False,
            "ativa_73": False, "veredito": "NO_GO_LEDTRIG11_HW"}


def ledtrig11_pode_dirigir_torch_flash(nome):
    # Fail-closed: nenhum trigger deste desenho pode, nem os do catalogo.
    return False
