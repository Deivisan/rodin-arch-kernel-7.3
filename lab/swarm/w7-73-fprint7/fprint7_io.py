"""IO estrito fprint7: JSON sem duplicada/constante, sem float."""
import json
import re

from fprint7_regras import Falha, PROIBIDOS

IP_RE = re.compile(r"\b\d{1,3}(?:\.\d{1,3}){3}\b")


def carregar(texto):
    """JSON estrito: chave duplicada e constante nao-JSON sao FAIL."""
    def hook(pairs):
        obj = {}
        for k, v in pairs:
            if k in obj:
                raise Falha(f"chave duplicada no JSON: {k!r}")
            obj[k] = v
        return obj
    try:
        return json.loads(texto, object_pairs_hook=hook,
                          parse_constant=lambda c: (_ for _ in ()).throw(
                              Falha(f"constante proibida: {c}")))
    except Falha:
        raise
    except Exception as e:  # JSON invalido = FAIL, nunca PASS
        raise Falha(f"JSON invalido: {e}") from e


def sem_float(obj, caminho="$"):
    if isinstance(obj, float):
        raise Falha(f"float proibido em {caminho}: {obj!r}")
    if isinstance(obj, dict):
        for k, v in obj.items():
            sem_float(v, f"{caminho}.{k}")
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            sem_float(v, f"{caminho}[{i}]")


def sem_proibido(obj, caminho="$"):
    """Sem biometria/operacao, sem IP, sem caminho absoluto no manifesto."""
    if isinstance(obj, str):
        baixo = obj.lower()
        for token in PROIBIDOS:
            if token in baixo:
                raise Falha("conteudo proibido neste manifesto "
                            f"({token!r}) em {caminho}")
        if IP_RE.search(obj):
            raise Falha(f"endereco IP proibido neste manifesto em {caminho}")
    elif isinstance(obj, dict):
        for k, v in obj.items():
            sem_proibido(k, f"{caminho}.<chave>")
            sem_proibido(v, f"{caminho}.{k}")
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            sem_proibido(v, f"{caminho}[{i}]")
