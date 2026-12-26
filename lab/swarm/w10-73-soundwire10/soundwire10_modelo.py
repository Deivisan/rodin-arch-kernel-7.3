"""Modelo puro SoundWire rodin/MT6899 (7.3, offline, HW=0, NAO-FLASHABLE).

Eixo novo: desenho SoundWire (MIPI) com presenca null honesta. Nenhuma
lane anterior (w1-w6 audio, w9 UCM) menciona SoundWire; a rota conhecida
do snapshot 6.6 e spk-i2s (I2S_OUT0/IN0) com backend FS19xx via DL0 --
I2S nao e SoundWire, e DL0/FS19xx (playback ja derrubou o aparelho) e
DL1 seguem em quarentena critica. Presenca null vale mais que master,
slave ou stream inventados a partir de outro SoC. Este modulo nao
enumera barramento, nao abre stream e nao autoriza nada:
authorizes=false e invariante.
"""
import json
import re
import unicodedata
from pathlib import Path

LANE_DIR = Path(__file__).resolve().parent

DIMENSOES = ("master-controller", "slave-codec-hipotese", "data-port",
             "stream-transporte", "clock-frame", "enumeracao-device-id",
             "bank-switch", "dt-binding", "firmware-blob",
             "spk-i2s-nao-soundwire", "dl0-fs19xx", "dl1")
QUARENTENA = ("slave-codec-hipotese", "stream-transporte",
              "firmware-blob", "dl0-fs19xx", "dl1")

# Nomes que nunca podem ser destino de resolucao nesta lane.
TOKENS_QUARENTENA = frozenset({"dl0", "dl1", "fs19xx"})


def soundwire10_normalizar(texto):
    """Minusculas, sem acento; nao-str vira '' (fail-closed no chamador)."""
    if not isinstance(texto, str):
        return ""
    sem_acento = unicodedata.normalize("NFKD", texto)
    sem_acento = "".join(c for c in sem_acento
                         if not unicodedata.combining(c))
    return sem_acento.lower()


def soundwire10_tokens(texto):
    """Tokens alfanumericos normalizados (separadores nao escondem token)."""
    return re.findall(r"[a-z0-9]+", soundwire10_normalizar(texto))


def soundwire10_em_quarentena(nome):
    """True se o nome cita DL0, DL1 ou FS19xx, mesmo com separador/acento."""
    toks = soundwire10_tokens(nome)
    if TOKENS_QUARENTENA & set(toks):
        return True
    junto = "".join(toks)  # 'dl-0' / 'd.l.1' nao escapam pelo separador
    return any(t in junto for t in TOKENS_QUARENTENA)


def soundwire10_load_contrato(path=None):
    p = Path(path) if path else LANE_DIR / "soundwire10_contrato.json"
    return json.loads(p.read_text(encoding="utf-8"))


def _item(contrato, dimensao):
    c = contrato if contrato is not None else soundwire10_load_contrato()
    if not isinstance(c, dict):
        return None
    for item in c.get("dimensoes", []):
        if isinstance(item, dict) and item.get("id") == dimensao:
            return item
    return None


def soundwire10_resolver_presenca(dimensao, contrato=None):
    """Presenca da dimensao no 7.3: sempre None nesta lane.

    Fail-closed: dimensao desconhecida, tipo errado ou contrato
    adulterado afirmando presenca (inclusive citando DL0/DL1/FS19xx)
    tambem devolve None -- presenca so nasce de fonte primaria 7.3
    revisada em lane separada, nunca deste desenho.
    """
    if dimensao not in DIMENSOES:
        return None
    item = _item(contrato, dimensao)
    if item is None:
        return None
    presenca = item.get("presenca")
    if presenca is not None and soundwire10_em_quarentena(str(presenca)):
        return None
    return presenca if presenca is None else None


def soundwire10_resolver_slave(endereco, contrato=None):
    """Slave por endereco de enumeracao: sempre None (nada enumerado)."""
    if not isinstance(endereco, int) or isinstance(endereco, bool):
        return None
    if endereco < 0:
        return None
    c = contrato if contrato is not None else soundwire10_load_contrato()
    presenca = c.get("presenca") if isinstance(c, dict) else None
    if not isinstance(presenca, dict):
        return None
    slave = presenca.get("slave_73")
    if slave is not None and soundwire10_em_quarentena(str(slave)):
        return None
    return slave if slave is None else None


def soundwire10_resolver_stream(dimensao, contrato=None):
    """Stream/data-port da dimensao: sempre None (nada a transportar)."""
    if dimensao not in DIMENSOES:
        return None
    item = _item(contrato, dimensao)
    if item is None:
        return None
    stream = item.get("stream")
    if stream is not None and soundwire10_em_quarentena(str(stream)):
        return None
    return stream if stream is None else None


def soundwire10_acoes_permitidas(dimensao, contrato=None):
    """Acoes permitidas da dimensao: sempre [] nesta lane."""
    if dimensao not in DIMENSOES:
        return None
    item = _item(contrato, dimensao)
    if item is None:
        return None
    acoes = item.get("acoes_permitidas")
    return acoes if acoes == [] else []
