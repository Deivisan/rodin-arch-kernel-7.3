#!/usr/bin/env python3
"""w8-73-checkpatch8: fingerprint estavel de achado checkpatch (proposto).

Eixo novo vs w1-73-checkpatch (ausencia do script/modos/supressoes):
identidade de achado para baseline/ratchet. A linha absoluta fica FORA
do fingerprint (drift de linha nao cria achado "novo" nem apaga antigo);
tipo+severidade+path relativo+contexto normalizado ficam DENTRO.
Offline, sintetico, HW=0, authorizes=false. Nao prova nada em HW.
"""
import hashlib
import re

SEVERIDADES = ("ERROR", "WARNING", "CHECK")
ORDEM_SEVERIDADE = {"CHECK": 0, "WARNING": 1, "ERROR": 2}
_TIPO_RE = re.compile(r"^[A-Z][A-Z0-9_]{2,63}$")
_FP_RE = re.compile(r"^[0-9a-f]{64}$")


def normalizar_contexto(contexto):
    """Colapsa whitespace e apara; nao altera caixa (codigo e sensivel)."""
    if not isinstance(contexto, str):
        return None
    norm = " ".join(contexto.split())
    return norm or None


def validar_achado(achado):
    """Retorna lista de codigos de erro; vazio = achado bem-formado."""
    e = []
    if not isinstance(achado, dict):
        return ["ACHADO_NAO_OBJETO"]
    if set(achado) != {"tipo", "severidade", "path", "contexto", "linha"}:
        e.append("ACHADO_CAMPOS")
    tipo = achado.get("tipo")
    if not isinstance(tipo, str) or not _TIPO_RE.match(tipo):
        e.append("TIPO_INVALIDO")
    if achado.get("severidade") not in SEVERIDADES:
        e.append("SEVERIDADE_INVALIDA")
    path = achado.get("path")
    if not isinstance(path, str) or not path.strip():
        e.append("PATH_VAZIO")
    elif (
        path.startswith("/")
        or "\\" in path
        or ".." in path.split("/")
        or ":" in path
        or path != path.strip()
        or "//" in path
    ):
        e.append("PATH_NAO_RELATIVO_LIMPO")
    if normalizar_contexto(achado.get("contexto")) is None:
        e.append("CONTEXTO_VAZIO")
    linha = achado.get("linha")
    # bool e subclasse de int: rejeitar explicitamente (anti-bloqueio)
    if type(linha) is not int or linha < 1:
        e.append("LINHA_INVALIDA")
    return e


def chave_sem_severidade(achado):
    """Identidade ignorando severidade: detecta downgrade que esconde."""
    return (
        achado.get("tipo"),
        achado.get("path"),
        normalizar_contexto(achado.get("contexto")),
    )


def fingerprint(achado):
    """sha256 hex dos campos estaveis; linha absoluta excluida de proposito."""
    erros = validar_achado(achado)
    if erros:
        raise ValueError("achado invalido: " + ",".join(erros))
    material = "\x1f".join(
        [
            achado["tipo"],
            achado["severidade"],
            achado["path"],
            normalizar_contexto(achado["contexto"]),
        ]
    )
    return hashlib.sha256(material.encode("utf-8")).hexdigest()


def fingerprint_valido(valor):
    return isinstance(valor, str) and bool(_FP_RE.match(valor))
