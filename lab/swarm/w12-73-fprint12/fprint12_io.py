"""JSON estrito + varredura de proibidos (w12-73-fprint12)."""
import json
import re

from fprint12_regras import TOKENS_PROIBIDOS

_IP_RE = re.compile(r"\b\d{1,3}(?:\.\d{1,3}){3}\b")


class ErroFormato(ValueError):
    pass


def _sem_duplicadas(pares):
    obj = {}
    for chave, valor in pares:
        if chave in obj:
            raise ErroFormato(f"chave duplicada: {chave}")
        obj[chave] = valor
    return obj


def _constante_proibida(nome):
    raise ErroFormato(f"constante proibida: {nome}")


def carregar_texto(texto):
    try:
        return json.loads(
            texto,
            object_pairs_hook=_sem_duplicadas,
            parse_constant=_constante_proibida,
        )
    except ErroFormato:
        raise
    except (json.JSONDecodeError, TypeError) as exc:
        raise ErroFormato(f"json invalido: {exc}") from exc


def carregar(caminho):
    with open(caminho, encoding="utf-8") as fh:
        return carregar_texto(fh.read())


def varrer_proibidos(obj, caminho="$"):
    """Devolve lista de motivos: float, token proibido ou IP."""
    motivos = []
    if isinstance(obj, float):
        motivos.append(f"{caminho}: float proibido")
    elif isinstance(obj, dict):
        for chave, valor in obj.items():
            if not isinstance(chave, str):
                motivos.append(f"{caminho}: chave nao-string")
                continue
            baixo = chave.lower()
            for token in TOKENS_PROIBIDOS:
                if token in baixo:
                    motivos.append(f"{caminho}.{chave}: token proibido")
            motivos += varrer_proibidos(valor, f"{caminho}.{chave}")
    elif isinstance(obj, list):
        for i, valor in enumerate(obj):
            motivos += varrer_proibidos(valor, f"{caminho}[{i}]")
    elif isinstance(obj, str):
        baixo = obj.lower()
        for token in TOKENS_PROIBIDOS:
            if token in baixo:
                motivos.append(f"{caminho}: token proibido")
        if _IP_RE.search(obj):
            motivos.append(f"{caminho}: endereco ip proibido")
    return motivos
