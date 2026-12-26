#!/usr/bin/env python3
"""Checker fail-closed do desenho VFS (w16-73-vfs16).

Teto: bloqueado-nenhum-gate-cumprido-nao-flashable. Presenca null e
zero mount alegado sao o estado honesto; tabela de desenho perfeita
nao autoriza montar, remount, bind, pivot, boot ou flash.
Uso: vfs16_checker.py [matriz.json ...]  (exit 0 = teto ok, 1 = FAIL,
2 = entrada ilegivel/recusada)
"""
import json
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from vfs16_policy import (  # noqa: E402
    ACOES_PROIBIDAS, DECISAO, DISPOSITIVO, GATES, KERNEL, LACUNAS, LANE,
    LANE_EROFS_REFERENCIA, LANE_F2FS_REFERENCIA,
    LANE_NAMESPACES_REFERENCIA, LANE_OVERLAYFS_REFERENCIA, MOUNT_FALSE,
    MOUNT_NULL, PLACAR, POLITICA_BOOL, PONTOS, PRESENCA_KEYS,
    PROPAGACAO_DESENHO, RELACAO_BOOL, SOC, VEREDITO_TETO,
)

TOP_KEYS = {
    "lane", "kernel", "dispositivo", "soc", "flashable", "authorizes",
    "hw", "rc", "placar", "gates", "gates_cumpridos", "veredito",
    "presenca", "pontos", "mount", "relacao", "politica",
    "decisao_desenho", "resumo", "acoes_proibidas", "acoes_agora",
    "lacunas",
}
PONTO_KEYS = {"ordem", "ponto", "tipo_desenho", "flags_desenho",
              "propagacao_desenho", "escrita_desenho", "presenca",
              "montado_agora", "exige_gates"}
DECISAO_KEYS = {"ordem", "cenario", "caminho_desenho",
                "monta_no_desenho", "exige_gates", "autorizado_agora"}
# Comando/dispositivo contrabandeado em qualquer string (NFKD).
CONTRABANDO = ["mount agora", "mount -o", "mount -t", "umount",
               "remount,rw", "pivot_root(", "move_mount", "fsmount",
               "fsopen", "/dev/block", "mkfs", "fastboot",
               "flash agora", "reboot agora"]
IP = re.compile(r"\b\d{1,3}(?:\.\d{1,3}){3}\b")
SEGREDO_KEYS = {"content", "base64", "password", "senha", "token",
                "private_key", "chave_privada", "serial"}


def _int(v):
    return type(v) is int  # bool nao e int aqui


def _bool(v):
    return type(v) is bool


def _norm(s):
    return unicodedata.normalize("NFKD", s).encode(
        "ascii", "ignore").decode().lower()


def _walk(obj, err):
    """Float, segredo, IP, home, .pyc e contrabando: sempre reprova."""
    if isinstance(obj, float):
        err("float proibido")
    elif isinstance(obj, dict):
        for k, v in obj.items():
            if k in SEGREDO_KEYS:
                err("chave de segredo/conteudo: %s" % k)
            _walk(v, err)
    elif isinstance(obj, list):
        for v in obj:
            _walk(v, err)
    elif isinstance(obj, str):
        low = _norm(obj)
        for tok in CONTRABANDO:
            if tok in low:
                err("contrabando: %s" % tok)
        if IP.search(obj):
            err("IP literal proibido")
        if "/home/" in obj or obj.startswith("~/"):
            err("caminho de home proibido")
        if obj.endswith(".pyc"):
            err(".pyc proibido")


def _bool_exato(obj, esperado, nome, err):
    if not isinstance(obj, dict) or set(obj) != set(esperado):
        err("%s malformado" % nome)
        return
    for campo, valor in esperado.items():
        if not _bool(obj[campo]) or obj[campo] is not valor:
            err("%s.%s deve ser bool %s" % (nome, campo, valor))


def validate(doc):
    erros = []

    def err(msg):
        erros.append(msg)

    if not isinstance(doc, dict):
        return ["topo nao e objeto"]
    _walk(doc, err)
    if set(doc) != TOP_KEYS:
        err("chaves topo %s" % sorted(set(doc) ^ TOP_KEYS))
        return erros
    if doc["lane"] != LANE or doc["kernel"] != KERNEL \
            or doc["dispositivo"] != DISPOSITIVO or doc["soc"] != SOC:
        err("identidade lane/kernel/dispositivo/soc")
    if doc["flashable"] is not False or doc["authorizes"] is not False:
        err("flashable/authorizes devem ser false exato")
    if not _int(doc["hw"]) or doc["hw"] != 0:
        err("hw deve ser inteiro 0")
    if not _int(doc["rc"]) or doc["rc"] != 0:
        err("rc deve ser inteiro 0")
    placar = doc["placar"]
    if not isinstance(placar, dict) or set(placar) != {"feitos", "total"} \
            or not _int(placar.get("feitos")) \
            or not _int(placar.get("total")) \
            or placar != PLACAR:
        err("placar deve ser %s intacto" % PLACAR)
    gates = doc["gates"]
    if not isinstance(gates, list) or len(gates) != len(GATES):
        err("gates: quantidade")
    else:
        for i, g in enumerate(gates):
            if not isinstance(g, dict) or set(g) != {"gate", "estado"} \
                    or g["gate"] != GATES[i] \
                    or g["estado"] != "nao-cumprido":
                err("gate[%d] deve ser %s nao-cumprido" % (i, GATES[i]))
    if doc["gates_cumpridos"] != []:
        err("gates_cumpridos deve ser []")
    if doc["veredito"] != VEREDITO_TETO:
        err("veredito deve ser o teto bloqueado")

    presenca = doc["presenca"]
    if not isinstance(presenca, dict) \
            or set(presenca) != set(PRESENCA_KEYS):
        err("presenca malformada")
    else:
        for k in PRESENCA_KEYS:
            if presenca[k] is not None:
                err("presenca.%s deve ser null (nao conferida)" % k)

    pontos = doc["pontos"]
    if not isinstance(pontos, list) or len(pontos) != len(PONTOS):
        err("pontos: quantidade")
        pontos = []
    for i, p in enumerate(pontos):
        ponto, tipo, flags, escrita = PONTOS[i]
        if not isinstance(p, dict) or set(p) != PONTO_KEYS:
            err("ponto[%d] malformado" % i)
            continue
        if not _int(p["ordem"]) or p["ordem"] != i:
            err("ponto[%d].ordem" % i)
        if p["ponto"] != ponto or p["tipo_desenho"] != tipo:
            err("ponto[%d] deve ser %s/%s" % (i, ponto, tipo))
        if p["flags_desenho"] != flags:
            err("ponto[%d].flags_desenho deve ser %s" % (i, flags))
        if p["propagacao_desenho"] != PROPAGACAO_DESENHO:
            err("ponto[%d].propagacao_desenho deve ser private" % i)
        if p["escrita_desenho"] != escrita:
            err("ponto[%d].escrita_desenho deve ser %s" % (i, escrita))
        if p["presenca"] is not None:
            err("ponto[%d].presenca deve ser null" % i)
        if p["montado_agora"] is not False:
            err("ponto[%d].montado_agora deve ser false (sem mount "
                "alegado)" % i)
        if p["exige_gates"] is not True:
            err("ponto[%d].exige_gates deve ser true" % i)

    mount = doc["mount"]
    mount_keys = set(MOUNT_FALSE) | set(MOUNT_NULL) \
        | {"quantidade_realizada"}
    if not isinstance(mount, dict) or set(mount) != mount_keys:
        err("mount malformado")
    else:
        for k in MOUNT_FALSE:
            if mount[k] is not False:
                err("mount.%s deve ser false exato" % k)
        if not _int(mount["quantidade_realizada"]) \
                or mount["quantidade_realizada"] != 0:
            err("mount.quantidade_realizada deve ser inteiro 0")
        for k in MOUNT_NULL:
            if mount[k] is not None:
                err("mount.%s deve ser null (sem mount alegado)" % k)

    relacao = doc["relacao"]
    refs = {
        "lane_erofs_referencia": LANE_EROFS_REFERENCIA,
        "lane_overlayfs_referencia": LANE_OVERLAYFS_REFERENCIA,
        "lane_f2fs_referencia": LANE_F2FS_REFERENCIA,
        "lane_namespaces_referencia": LANE_NAMESPACES_REFERENCIA,
    }
    if not isinstance(relacao, dict) \
            or set(relacao) != set(refs) | set(RELACAO_BOOL):
        err("relacao malformada")
    else:
        for k, v in refs.items():
            if relacao[k] != v:
                err("relacao.%s deve ser %s" % (k, v))
        _bool_exato({k: relacao[k] for k in RELACAO_BOOL},
                    RELACAO_BOOL, "relacao", err)

    _bool_exato(doc["politica"], POLITICA_BOOL, "politica", err)

    decisao = doc["decisao_desenho"]
    if not isinstance(decisao, list) or len(decisao) != len(DECISAO):
        err("decisao_desenho: quantidade")
        decisao = []
    for i, d in enumerate(decisao):
        cenario, caminho, monta = DECISAO[i]
        if not isinstance(d, dict) or set(d) != DECISAO_KEYS:
            err("decisao[%d] malformada" % i)
            continue
        if not _int(d["ordem"]) or d["ordem"] != i:
            err("decisao[%d].ordem" % i)
        if d["cenario"] != cenario or d["caminho_desenho"] != caminho:
            err("decisao[%d] cenario/caminho" % i)
        if not _bool(d["monta_no_desenho"]) \
                or d["monta_no_desenho"] is not monta:
            err("decisao[%d].monta_no_desenho" % i)
        if d["exige_gates"] is not True:
            err("decisao[%d].exige_gates deve ser true" % i)
        if d["autorizado_agora"] is not False:
            err("decisao[%d].autorizado_agora deve ser false" % i)

    # Resumo recomputa das tabelas; nao aceita numero declarado solto.
    resumo = doc["resumo"]
    esperado = {
        "pontos": len(pontos),
        "cenarios": len(decisao),
        "autorizados_agora": sum(
            1 for d in decisao
            if isinstance(d, dict) and d.get("autorizado_agora") is True),
        "mounts_realizados": mount.get("quantidade_realizada")
        if isinstance(mount, dict) else -1,
        "pontos_montados": sum(
            1 for p in pontos
            if isinstance(p, dict) and p.get("montado_agora") is True),
    }
    if not isinstance(resumo, dict) or set(resumo) != set(esperado) \
            or any(not _int(resumo[k]) or resumo[k] != v
                   for k, v in esperado.items()) \
            or esperado["autorizados_agora"] != 0 \
            or esperado["mounts_realizados"] != 0 \
            or esperado["pontos_montados"] != 0:
        err("resumo nao recomputa / contadores devem ser 0")

    if doc["acoes_proibidas"] != ACOES_PROIBIDAS:
        err("acoes_proibidas deve ser a lista exata")
    if doc["acoes_agora"] != []:
        err("acoes_agora deve ser []")
    if doc["lacunas"] != LACUNAS:
        err("lacunas deve ser a lista exata nao-vazia")
    return erros


def _load(path):
    def sem_duplicada(pares):
        obj = {}
        for k, v in pares:
            if k in obj:
                raise ValueError("chave duplicada: %s" % k)
            obj[k] = v
        return obj

    def sem_constante(nome):
        raise ValueError("constante recusada: %s" % nome)

    with open(path, encoding="utf-8") as fh:
        return json.load(fh, object_pairs_hook=sem_duplicada,
                         parse_constant=sem_constante)


def main(argv):
    aqui = Path(__file__).resolve().parent
    paths = argv[1:] or [str(aqui / "vfs16_matriz.json")]
    rc = 0
    for path in paths:
        try:
            doc = _load(path)
        except Exception as exc:  # ilegivel = fail-closed
            print("FAIL(rc2) %s: %s" % (path, exc))
            rc = max(rc, 2)
            continue
        erros = validate(doc)
        print("%s %s%s" % ("PASS" if not erros else "FAIL", path,
                           "" if not erros else ": " + "; ".join(erros)))
        rc = max(rc, 1 if erros else 0)
    return rc


if __name__ == "__main__":
    sys.exit(main(sys.argv))
