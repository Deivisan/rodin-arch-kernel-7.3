"""Parsers somente-leitura de snapshots cpuidle (texto, offline).

Texto vazio = desconhecido (None), nunca estado/governor inventado.
Duplicata, campo desconhecido e numero negativo sao erro. Os valores
parseados sao intake de snapshot rotulado; nao provam HW no rodin 7.3
nem preenchem latencia/residencia do spec (que seguem null).
"""

import re

_CAMPOS = {"name", "latency", "residency", "usage", "time", "disable"}
_LINHA = re.compile(r"^state([0-9]+)\.([a-z]+)=(.+)$")
_GOVERNORS = {"menu", "teo", "ladder", "haltpoll"}


def _int_nao_negativo(valor, campo):
    if not re.fullmatch(r"-?[0-9]+", valor):
        raise ValueError("%s nao e inteiro: %r" % (campo, valor))
    numero = int(valor)
    if numero < 0:
        raise ValueError("%s negativo: %d" % (campo, numero))
    return numero


def parse_sysfs_snapshot(texto):
    """`state<N>.<campo>=<valor>` por linha -> {N: {campo: valor}}."""
    if not isinstance(texto, str):
        raise ValueError("snapshot nao e texto")
    if not texto.strip():
        return None
    estados = {}
    for linha in texto.strip().splitlines():
        linha = linha.strip()
        if not linha:
            continue
        m = _LINHA.match(linha)
        if not m:
            raise ValueError("linha invalida: %r" % linha)
        indice, campo, valor = int(m.group(1)), m.group(2), m.group(3)
        if campo not in _CAMPOS:
            raise ValueError("campo desconhecido: %r" % campo)
        estado = estados.setdefault(indice, {})
        if campo in estado:
            raise ValueError("duplicata state%d.%s" % (indice, campo))
        if campo == "name":
            if not valor.strip():
                raise ValueError("name vazio")
            estado[campo] = valor.strip()
        elif campo == "disable":
            numero = _int_nao_negativo(valor, campo)
            if numero not in (0, 1):
                raise ValueError("disable fora de 0/1: %d" % numero)
            estado[campo] = numero
        else:
            estado[campo] = _int_nao_negativo(valor, campo)
    if not estados:
        return None
    if sorted(estados) != list(range(len(estados))):
        raise ValueError("indices de estado com buraco")
    return estados


def parse_governors(texto):
    """Lista `available_governors`: vazio=None, duplicata/desconhecido=erro."""
    if not isinstance(texto, str):
        raise ValueError("governors nao e texto")
    if not texto.strip():
        return None
    nomes = texto.split()
    if len(set(nomes)) != len(nomes):
        raise ValueError("governor duplicado")
    for nome in nomes:
        if nome not in _GOVERNORS:
            raise ValueError("governor desconhecido: %r" % nome)
    return nomes
