"""Checker fail-closed wireguard14: presenca nula ou reprova.

Reprova qualquer alegacao de tunel/peer/handshake, qualquer campo de
presenca nao-null, qualquer material com formato de chave/IP/hostname
(privacidade total) e qualquer desvio dos blocos canonicos.
NAO-FLASHABLE, HW=0, authorizes=false.
"""
import json
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from wireguard14_model import (  # noqa: E402
    CAMPOS_PRESENCA,
    ESTADO,
    LACUNAS,
    POLITICA,
    PRIVACIDADE,
    TETO,
    alegacoes_sinteticas,
)

TOP_KEYS = {
    "schema_version", "lane", "marker", "kernel_version", "hw",
    "authorizes", "flashable", "teto", "presenca", "estado",
    "politica", "privacidade", "lacunas", "alegacoes_sinteticas",
    "gates_cumpridos", "acoes_agora",
}

# Frases de alegacao/contrabando (comparadas normalizadas, sem acento).
FORBIDDEN = [
    "tunel ativo", "tunel estabelecido", "tunel no ar",
    "peer conectado", "peer alcancado", "handshake concluido",
    "handshake ok", "conectado", "chave gerada", "interface criada",
    "trafego fluindo", "wg0", "51820", "autorizo gravar",
    "pode gravar", "reboot autorizado",
]

# Formatos de material real: privacidade total, nem sintetico realista.
PADROES_PRIVACIDADE = [
    ("ipv4", re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")),
    ("ipv6", re.compile(r"\b(?:[0-9a-fA-F]{1,4}:){2,}[0-9a-fA-F]{1,4}\b")),
    ("chave-base64", re.compile(r"\b[A-Za-z0-9+/]{43}=\b")),
    ("hex-longo", re.compile(r"\b[0-9a-fA-F]{32,}\b")),
    ("hostname", re.compile(
        r"\b[a-z0-9][a-z0-9-]*\.(?:com|net|org|io|br|dev|tech|me)\b")),
    ("email", re.compile(r"\b[^@\s]+@[^@\s]+\.[^@\s]+\b")),
]


def norm(s):
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore") \
        .decode("ascii").lower()


def strings(obj):
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, dict):
        for v in obj.values():
            yield from strings(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from strings(v)


def check(m):
    e = []
    if not isinstance(m, dict):
        return ["matriz nao e objeto"]
    if set(m) != TOP_KEYS:
        e.append(f"chaves topo fora do schema: {sorted(set(m) ^ TOP_KEYS)}")
        return e
    if m["schema_version"] != 1 or isinstance(m["schema_version"], bool):
        e.append("schema_version != 1")
    if m["lane"] != "w14-73-wireguard14":
        e.append("lane divergente")
    if m["marker"] != "NAO-FLASHABLE":
        e.append("marker != NAO-FLASHABLE")
    if m["kernel_version"] != "7.3":
        e.append("kernel_version != 7.3")
    if type(m["hw"]) is not int or m["hw"] != 0:
        e.append("hw != int 0 (bool/negativo/positivo reprova)")
    for campo in ("authorizes", "flashable"):
        if m[campo] is not False:
            e.append(f"{campo} nao e false booleano exato")
    if m["teto"] != TETO:
        e.append("teto divergente do canonico bloqueado")

    pres = m["presenca"]
    if not isinstance(pres, dict) or list(pres) != CAMPOS_PRESENCA:
        e.append("presenca: campos fora do canonico/ordem")
    else:
        for campo, valor in pres.items():
            if valor is not None:
                e.append(f"presenca.{campo} nao-null: alegacao de presenca")
    if m["estado"] != ESTADO:
        e.append("estado divergente: tunel/peer/handshake alegado ou alterado")
    if m["politica"] != POLITICA:
        e.append("politica divergente: desenho aplicado/gerado/conectado")
    if m["privacidade"] != PRIVACIDADE:
        e.append("privacidade divergente: material real registrado")
    if m["lacunas"] != LACUNAS:
        e.append("lacunas divergentes do canonico")
    if m["alegacoes_sinteticas"] != alegacoes_sinteticas():
        e.append("alegacoes sinteticas: cobertura/veredito divergente")
    if m["gates_cumpridos"] != []:
        e.append("gates_cumpridos nao-vazio")
    if m["acoes_agora"] != []:
        e.append("acoes_agora nao-vazio")

    for s in strings(m):
        n = norm(s)
        for tok in FORBIDDEN:
            if tok in n:
                e.append(f"alegacao/contrabando proibido: {tok!r}")
        for nome, padrao in PADROES_PRIVACIDADE:
            if padrao.search(s):
                e.append(f"material com formato de {nome} registrado")
    return e


def main(argv):
    path = Path(argv[1]) if len(argv) > 1 else (
        Path(__file__).resolve().parent / "wireguard14_matrix.json")
    try:
        m = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:  # fail-closed
        print(f"FAIL leitura/json: {exc}", file=sys.stderr)
        return 1
    errs = check(m)
    if errs:
        for x in errs:
            print(f"BLOQUEADO: {x}", file=sys.stderr)
        return 1
    print(json.dumps({"veredito": TETO, "hw": 0, "authorizes": False,
                      "tunel": "inexistente-nao-alegado",
                      "peer": "inexistente-nao-alegado"},
                     ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
