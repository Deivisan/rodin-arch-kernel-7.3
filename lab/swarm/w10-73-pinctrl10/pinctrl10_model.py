"""Modelo de proveniencia lexical de defines pinfunc (w10-73-pinctrl10).

NAO-FLASHABLE, HW=0, authorizes=false. Fonte primaria citada:
mt6899-pinfunc.h (fora do corpus, segundo w1-73-pinctrl). So 17 defines
mux0 estao provados (pinfunc 0064); nenhuma funcao alternativa e
conhecida, logo mux>0 / funcao != gpio e invencao e reprova. Este
modulo nao inventa funcao: apenas recalcula nome, contagens e cobertura.
"""
import re

HEADER = "mt6899-pinfunc.h"
CITATION = "0064-mux0"
PIN_MIN, PIN_MAX = 0, 234  # gpio-ranges 0..234 (w1-73-pinctrl)
# Unicos pinos com define mux0 provado (0064, via w1-73-pinctrl).
PROVEN_MUX0 = frozenset(
    {21, 22, 32, 40, 41, 42, 43, 64, 65, 74, 75, 76, 111, 131, 143, 144, 145})
_NAME_RE = re.compile(r"GPIO(0|[1-9][0-9]{0,2})")


def parse_name(name):
    """Retorna o pino embutido em 'GPIO<n>' canonico, ou None."""
    if type(name) is not str:
        return None
    m = _NAME_RE.fullmatch(name)
    return int(m.group(1)) if m else None


def canonical_name(pin):
    return f"GPIO{pin}" if type(pin) is int else None


def recount(defines):
    """Recalcula contagens a partir das entradas (nunca confia no claimed)."""
    proven_pins = set()
    proven = unknown = alt = 0
    for e in defines if type(defines) is list else []:
        if type(e) is not dict:
            continue
        if e.get("status") == "proven-mux0":
            proven += 1
            if type(e.get("pin")) is int:
                proven_pins.add(e["pin"])
        elif e.get("status") == "unknown":
            unknown += 1
        if type(e.get("mux")) is int and e["mux"] > 0:
            alt += 1
    total = len(defines) if type(defines) is list else 0
    return {
        "total": total,
        "proven_mux0": proven,
        "unknown": unknown,
        "alt_functions": alt,
        "complete_proven_set": proven_pins == set(PROVEN_MUX0),
    }
