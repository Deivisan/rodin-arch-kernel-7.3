"""Modelo puro (offline) da escala de brilho — lane w8-73-led8.

Funcoes matematicas sem I/O: nenhum acesso a hardware, sysfs ou rede.
O modelo linear e hipotetico; a curva real do rodin/MT6899 no 7.3 e
desconhecida (prova_hw=0). A referencia 6000/16383 e contexto do 6.6,
nunca prova do 7.3 nem max_brightness importado.
"""


def led8_clamp(valor, minimo, maximo):
    """Satura valor em [minimo, maximo]; rejeita bool e faixa invalida."""
    for v in (valor, minimo, maximo):
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            raise TypeError("led8: numero esperado (bool nao passa)")
    if minimo > maximo:
        raise ValueError("led8: faixa invalida")
    return max(minimo, min(maximo, valor))


def led8_razao(numerador, denominador):
    """Razao em [0,1]; fail-closed p/ bool, denominador<=0 ou num>den."""
    for v in (numerador, denominador):
        if isinstance(v, bool) or not isinstance(v, int):
            raise TypeError("led8: int esperado (bool nao passa)")
    if denominador <= 0 or numerador < 0 or numerador > denominador:
        raise ValueError("led8: razao fora de [0,1]")
    return numerador / denominador


def led8_pontos_validos(pontos):
    """Invariantes do modelo: 0->0, 100->100, monotonico, dentro de 0..100."""
    if not isinstance(pontos, list) or len(pontos) < 3:
        return False
    entradas, saidas = [], []
    for p in pontos:
        if not isinstance(p, dict) or set(p) != {"entrada_pct", "saida_pct", "provado_73"}:
            return False
        if p["provado_73"] is not False:
            return False
        for k in ("entrada_pct", "saida_pct"):
            if isinstance(p[k], bool) or not isinstance(p[k], (int, float)):
                return False
            if not 0 <= p[k] <= 100:
                return False
        entradas.append(p["entrada_pct"]); saidas.append(p["saida_pct"])
    if entradas[0] != 0 or saidas[0] != 0:      # zero e off
        return False
    if entradas[-1] != 100 or saidas[-1] != 100:  # saturacao no teto
        return False
    if entradas != sorted(entradas) or len(set(entradas)) != len(entradas):
        return False
    return saidas == sorted(saidas)  # monotonicidade nao-decrescente
