#!/usr/bin/env python3
"""Checker therm12 (stdlib, so le JSON). Exit 0 PASS / 1 FAIL / 2 ilegivel.
Saida JSON sempre com authorizes=false. NAO-FLASHABLE, HW=0."""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from therm12_matrix import (  # noqa: E402
    DEVICE, FLIP_BLOCKER0, KERNEL, LANE, MODELO, POLITICA, SCHEMA, SOC,
    TOPOLOGIA_FALSA, avaliar_topologia,
)

MAX_BYTES = 256 * 1024
CHAVES_TOPO = {
    "schema", "kernel", "device", "soc", "lane", "nao_flashable",
    "flashable", "authorizes", "authorizes_flip", "hw_prova",
    "cooling_maps", "cooling_maps_count", "zonas", "topologia",
    "politica", "decisao", "flip_blockers",
}
CHAVES_ZONA = {"type", "status", "papel", "sensor_ref",
               "canal_placeholder", "agrega", "pai", "trips"}
CHAVES_TOPOLOGIA = {"modelo", "cardinalidade_esperada"} | set(TOPOLOGIA_FALSA)
CHAVES_DECISAO = {"flip", "enable", "authorizes", "authorizes_flip"}
PROIBIDAS = {
    "command", "cmd", "shell", "flash", "fastboot", "reboot",
    "write_trip", "trip_temp", "hysteresis", "governor", "cur_state",
    "mode", "emul_temp", "sysfs_path", "cooling_device", "cdev",
    "authorizes_hw", "token", "password", "secret",
}
CONTEUDO_PROIBIDO = re.compile(
    r"(https?://|/dev/|/sys/|/proc/|\.\./|\b\d{1,3}(\.\d{1,3}){3}\b|[;|&$`<>\\])")


def _bool_falso(v):
    return v is False


def _scan(obj, erros):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k in PROIBIDAS:
                erros.append("CHAVE_PROIBIDA")
            _scan(v, erros)
    elif isinstance(obj, list):
        for v in obj:
            _scan(v, erros)
    elif isinstance(obj, str):
        if CONTEUDO_PROIBIDO.search(obj) or obj.startswith("/"):
            erros.append("CONTEUDO_PROIBIDO")


def verificar(m):
    erros = []
    if not isinstance(m, dict):
        return ["MANIFESTO_TIPO_INVALIDO"]
    if set(m) != CHAVES_TOPO:
        erros.append("CHAVES_TOPO_INVALIDAS")
    for campo, esperado in (("schema", SCHEMA), ("kernel", KERNEL),
                            ("device", DEVICE), ("soc", SOC),
                            ("lane", LANE), ("politica", POLITICA)):
        if m.get(campo) != esperado:
            erros.append("IDENTIDADE_INVALIDA")
    if m.get("nao_flashable") is not True:
        erros.append("NAO_FLASHABLE_INVALIDO")
    for campo in ("flashable", "authorizes", "authorizes_flip"):
        if not _bool_falso(m.get(campo)):
            erros.append("AUTORIZACAO_INVALIDA")
    hw = m.get("hw_prova")
    if not (isinstance(hw, int) and not isinstance(hw, bool)):
        erros.append("TIPO_INVALIDO")
    elif hw != 0:
        erros.append("HW_PROVA_NAO_ZERO")
    if m.get("cooling_maps") != []:
        erros.append("COOLING_MAP_NAO_AUTORIZADO")
    cnt = m.get("cooling_maps_count")
    if not (isinstance(cnt, int) and not isinstance(cnt, bool)) or cnt != 0:
        erros.append("COOLING_COUNT_DIVERGENTE")
    zonas = m.get("zonas")
    if isinstance(zonas, list):
        for z in zonas:
            if isinstance(z, dict) and set(z) != CHAVES_ZONA:
                erros.append("CHAVES_ZONA_INVALIDAS")
    erros += avaliar_topologia(zonas)
    topo = m.get("topologia")
    if not isinstance(topo, dict) or set(topo) != CHAVES_TOPOLOGIA:
        erros.append("TOPOLOGIA_INVALIDA")
    else:
        if topo.get("modelo") != MODELO:
            erros.append("MODELO_INVALIDO")
        card = topo.get("cardinalidade_esperada")
        if not (isinstance(card, int) and not isinstance(card, bool)) \
                or card != 2:
            erros.append("CARDINALIDADE_INVALIDA")
        for campo in TOPOLOGIA_FALSA:
            if not _bool_falso(topo.get(campo)):
                erros.append("TOPOLOGIA_PROIBIDA:" + campo)
    dec = m.get("decisao")
    if not isinstance(dec, dict) or set(dec) != CHAVES_DECISAO \
            or any(not _bool_falso(dec.get(c)) for c in CHAVES_DECISAO):
        erros.append("AUTORIZACAO_INVALIDA")
    fb = m.get("flip_blockers")
    if not isinstance(fb, list) or not fb or fb[0] != FLIP_BLOCKER0 \
            or not all(isinstance(x, str) and x for x in fb):
        erros.append("FLIP_BLOCKERS_INVALIDO")
    _scan(m, erros)
    return sorted(set(erros))


def _sem_duplicadas(pares):
    obj = {}
    for k, v in pares:
        if k in obj:
            raise ValueError("chave duplicada")
        obj[k] = v
    return obj


def main(argv):
    if len(argv) != 2:
        print(json.dumps({"veredito": "ILEGIVEL", "authorizes": False,
                          "erros": ["USO_INVALIDO"]}))
        return 2
    try:
        bruto = Path(argv[1]).read_bytes()
        if len(bruto) > MAX_BYTES:
            raise ValueError("manifesto grande demais")
        m = json.loads(bruto, object_pairs_hook=_sem_duplicadas,
                       parse_constant=lambda c: (_ for _ in ()).throw(
                           ValueError(c)))
    except Exception:
        print(json.dumps({"veredito": "ILEGIVEL", "authorizes": False,
                          "erros": ["JSON_ILEGIVEL"]}))
        return 2
    erros = verificar(m)
    print(json.dumps({"veredito": "PASS" if not erros else "FAIL",
                      "authorizes": False, "hw_prova": 0,
                      "cooling_maps": 0, "erros": erros},
                     ensure_ascii=False, sort_keys=True))
    return 0 if not erros else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
