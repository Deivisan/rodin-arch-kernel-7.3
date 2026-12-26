"""Modelo puro UCM rodin/MT6899 (7.3, offline, HW=0, NAO-FLASHABLE).

Eixo: desenho de verbos/use-cases ALSA UCM com rotas null. Nenhum verbo,
dispositivo ou modificador resolve rota, PCM ou sequencia de enable:
DL0/FS19xx (playback ja derrubou o aparelho) e DL1 estao em quarentena
critica, e rota null honesta vale mais que rota inventada. Este modulo
nao abre PCM, nao escreve mixer, nao aplica UCM e nao autoriza nada:
authorizes=false e invariante.
"""
import json
import re
import unicodedata
from pathlib import Path

LANE_DIR = Path(__file__).resolve().parent

VERBOS = ("HiFi", "VoiceCall", "VoiceCallIP", "Record")
DISPOSITIVOS = ("Speaker", "Earpiece", "Headphones", "MainMic",
                "HeadsetMic", "Bluetooth")
MODIFICADORES = ("PlayMusic", "CaptureVoice")
ROTAS_QUARENTENA = ("dl0-fs19xx", "dl1")

# Nomes de rota que nunca podem ser destino de resolucao nesta lane.
TOKENS_QUARENTENA = frozenset({"dl0", "dl1", "fs19xx"})


def alsaucm9_normalizar(texto):
    """Minusculas, sem acento; nao-str vira '' (fail-closed no chamador)."""
    if not isinstance(texto, str):
        return ""
    sem_acento = unicodedata.normalize("NFKD", texto)
    sem_acento = "".join(c for c in sem_acento
                         if not unicodedata.combining(c))
    return sem_acento.lower()


def alsaucm9_tokens(texto):
    """Tokens alfanumericos normalizados (separadores nao escondem token)."""
    return re.findall(r"[a-z0-9]+", alsaucm9_normalizar(texto))


def alsaucm9_rota_em_quarentena(nome):
    """True se o nome cita DL0, DL1 ou FS19xx, mesmo com separador/acento."""
    toks = alsaucm9_tokens(nome)
    if TOKENS_QUARENTENA & set(toks):
        return True
    junto = "".join(toks)  # 'dl-0' / 'd.l.1' nao escapam pelo separador
    return any(t in junto for t in TOKENS_QUARENTENA)


def alsaucm9_load_contrato(path=None):
    p = Path(path) if path else LANE_DIR / "alsaucm9_contrato.json"
    return json.loads(p.read_text(encoding="utf-8"))


def alsaucm9_resolver_rota(verbo, dispositivo, contrato=None):
    """Resolve (verbo, dispositivo) -> rota. Sempre None nesta lane.

    Fail-closed: verbo/dispositivo desconhecido, tipo errado ou par nao
    declarado no desenho tambem devolve None (nunca inventa rota, nunca
    cai para DL0/DL1 como fallback).
    """
    if verbo not in VERBOS or dispositivo not in DISPOSITIVOS:
        return None
    c = contrato if contrato is not None else alsaucm9_load_contrato()
    for v in c.get("verbos", []):
        if isinstance(v, dict) and v.get("id") == verbo:
            if dispositivo not in v.get("dispositivos", []):
                return None
            rota = v.get("rota")
            # Mesmo se o contrato for adulterado, quarentena nao resolve.
            if rota is not None and alsaucm9_rota_em_quarentena(str(rota)):
                return None
            return rota
    return None


def alsaucm9_sequencia(verbo, tipo, contrato=None):
    """Sequencia enable/disable do verbo: sempre [] (nada a aplicar)."""
    if verbo not in VERBOS or tipo not in ("enable_sequence",
                                           "disable_sequence"):
        return None
    c = contrato if contrato is not None else alsaucm9_load_contrato()
    for v in c.get("verbos", []):
        if isinstance(v, dict) and v.get("id") == verbo:
            seq = v.get(tipo)
            return seq if isinstance(seq, list) else None
    return None
