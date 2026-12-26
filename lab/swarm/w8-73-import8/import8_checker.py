#!/usr/bin/env python3
"""Checker w8-73-import8 (7.3, HW=0, NAO-FLASHABLE): plano de importacao
idempotente e sem perda/duplicacao dos staging preservados.

Eixo novo vs w1-73-import (inventario snapshot: totais/sha/colisao de
destino): aqui o objeto e a BIJECAO origem->destino com conservacao e
idempotencia no-clobber -- reimportar e no-op (skip_identico), destino
existente divergente bloqueia, copiar por cima nunca e permitido, e
conteudo (sha256) duplicado entre entradas bloqueia. Nao executa copia,
push nem flash: authorizes=false e invariante, teto e pedir revisao.
"""
import json
import re
import sys

LANE = "w8-73-import8"
PRESERVED_DIRS = 277  # declarado no dispatch; divergencia exige recontagem
WAVES = ("w1", "w2", "w3", "w4", "w5", "w6", "w7", "w8")
DEST_PREFIXES = ("lab/swarm/", "docs/swarm/", "tests/")
ACTIONS = ("copiar", "skip_identico")
TOP_KEYS = {"lane", "kernel", "flashable", "authorizes", "hw_evidence",
            "preserved_dirs", "waves", "entries", "totals", "gate",
            "evidence", "method"}
ENTRY_KEYS = {"origem", "destino", "sha256", "destino_sha256", "acao"}
TOTAL_KEYS = {"entradas", "copiar", "skip_identico"}
SHA_RE = re.compile(r"^[0-9a-f]{64}$")
IP_RE = re.compile(r"\b\d{1,3}(?:\.\d{1,3}){3}\b")
# tokens montados sem literal p/ o scan da lane nao se auto-disparar
FORBIDDEN = ("git " + "push", "git " + "merge", "fast" + "boot",
             "rm " + "-rf", "--" + "force", "/" + "ho" + "me/",
             "flash" + "able=true")


def _is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def _strings(obj):
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, dict):
        for k, v in obj.items():
            yield from _strings(k)
            yield from _strings(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from _strings(v)


def _rel_ok(p):
    return (isinstance(p, str) and bool(p) and not p.startswith("/")
            and ".." not in p.split("/") and "\\" not in p
            and ":" not in p.split("/")[0])


def check(ev):
    """Retorna (veredito, [bloqueadores]); PASS so sem bloqueador."""
    bad = []
    if not isinstance(ev, dict):
        return "BLOCK", ["evidence-nao-dict"]
    if set(ev) != TOP_KEYS:
        bad.append("chaves-topo-divergentes")
    if ev.get("lane") != LANE:
        bad.append("lane-errada")
    if ev.get("kernel") != "7.3":
        bad.append("kernel-errado")
    if ev.get("flashable") is not False:
        bad.append("flashable-nao-false-estrito")
    if ev.get("authorizes") is not False:
        bad.append("authorizes-nao-false-estrito")
    if not _is_int(ev.get("hw_evidence")) or ev.get("hw_evidence") != 0:
        bad.append("hw-evidence-nao-zero")
    if not _is_int(ev.get("preserved_dirs")) \
            or ev.get("preserved_dirs") != PRESERVED_DIRS:
        bad.append("preserved-dirs-diverge-277")
    for field in ("gate", "evidence", "method"):
        if not isinstance(ev.get(field), str) or not ev[field].strip():
            bad.append(f"{field}-vazio")

    waves = ev.get("waves")
    if not isinstance(waves, dict) or set(waves) != set(WAVES):
        bad.append("waves-chaves-divergentes")
        waves = {}
    else:
        if any(not _is_int(v) or v < 0 for v in waves.values()):
            bad.append("waves-valor-invalido")
        elif sum(waves.values()) != PRESERVED_DIRS:
            bad.append("waves-soma-nao-conserva-277")
        if _is_int(waves.get("w8")) and waves["w8"] < 1:
            bad.append("waves-w8-vazia")

    entries = ev.get("entries")
    if not isinstance(entries, list) or not entries:
        bad.append("entries-vazias")
        entries = []
    origens, destinos, shas = [], [], []
    counts = {"copiar": 0, "skip_identico": 0}
    for i, e in enumerate(entries):
        tag = f"entry[{i}]"
        if not isinstance(e, dict) or set(e) != ENTRY_KEYS:
            bad.append(f"{tag}-chaves-divergentes")
            continue
        origem, destino = e["origem"], e["destino"]
        sha, dsha, acao = e["sha256"], e["destino_sha256"], e["acao"]
        if not _rel_ok(origem) or not origem.startswith("staging/"):
            bad.append(f"{tag}-origem-invalida")
        if not _rel_ok(destino) \
                or not destino.startswith(DEST_PREFIXES):
            bad.append(f"{tag}-destino-fora-owns")
        if not isinstance(sha, str) or not SHA_RE.match(sha):
            bad.append(f"{tag}-sha256-invalido")
        if dsha is not None and (not isinstance(dsha, str)
                                 or not SHA_RE.match(dsha)):
            bad.append(f"{tag}-destino-sha256-invalido")
        if acao not in ACTIONS:
            bad.append(f"{tag}-acao-invalida")
        elif acao == "copiar":
            counts["copiar"] += 1
            # no-clobber + idempotencia: destino existente nunca recebe
            # copia; identico vira skip, divergente bloqueia.
            if dsha is not None:
                bad.append(f"{tag}-copiar-sobre-existente")
        else:
            counts["skip_identico"] += 1
            if dsha != sha:
                bad.append(f"{tag}-skip-sem-identidade")
        origens.append(origem)
        destinos.append(destino)
        shas.append(sha)
    # bijecao/conservacao: nada perdido, nada duplicado
    if len(set(origens)) != len(origens):
        bad.append("origem-duplicada")
    if len(set(destinos)) != len(destinos):
        bad.append("destino-duplicado")
    if len(set(shas)) != len(shas):
        bad.append("conteudo-duplicado")
    if entries and len(origens) != len(entries):
        bad.append("entrada-perdida")

    totals = ev.get("totals")
    if not isinstance(totals, dict) or set(totals) != TOTAL_KEYS:
        bad.append("totals-chaves-divergentes")
    elif any(not _is_int(v) or v < 0 for v in totals.values()):
        bad.append("totals-valor-invalido")
    elif totals != {"entradas": len(entries), **counts}:
        bad.append("totals-divergem-entries")

    for s in _strings(ev):
        low = s.lower()
        if any(tok in low for tok in FORBIDDEN) or IP_RE.search(s):
            bad.append("token-proibido")
            break
    return ("PASS" if not bad else "BLOCK"), bad


def main(argv):
    if len(argv) != 2:
        print("uso: import8_checker.py <evidence.json>", file=sys.stderr)
        return 2
    try:
        with open(argv[1], encoding="utf-8") as fh:
            ev = json.load(fh)
    except (OSError, ValueError) as exc:
        print(f"ERRO_LEITURA {exc}", file=sys.stderr)
        return 2
    verdict, bad = check(ev)
    print(verdict if verdict == "PASS"
          else "BLOCK " + ",".join(bad))
    return 0 if verdict == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
