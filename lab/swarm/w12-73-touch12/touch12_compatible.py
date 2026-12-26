"""Compatible/chip null: qualquer assertiva e rejeitada (fail-closed).

Sem fonte no repo 7.3 p/ modelo Goodix/compatible (w1). Logo: string
nao-vazia, string vazia, lista, numero -- tudo que nao seja None em
compatible/chip e violacao. Scan de texto DT/desenho tambem rejeita
node touch com compatible goodix/GTxxxx inventado nesta lane.
"""
import re

_PADRAO_COMPAT = re.compile(
    r"compatible\s*=\s*\"[^\"]*(goodix|gt\d{3,})[^\"]*\"", re.I)
_PADRAO_CHIP = re.compile(r"\bGT\d{3,}\b")


def checar_nulo(nome, valor):
    if valor is not None:
        return f"{nome} deve ser null (quarentena), veio {valor!r}"
    return None


def scan_texto(texto):
    """Retorna lista de violacoes de compatible/chip assertado."""
    if not isinstance(texto, str):
        return ["texto nao-string no scan de compatible"]
    viol = []
    if _PADRAO_COMPAT.search(texto):
        viol.append("compatible goodix assertado sem fonte")
    if _PADRAO_CHIP.search(texto):
        viol.append("modelo GTxxxx assertado sem fonte")
    return viol
