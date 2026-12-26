#!/usr/bin/env python3
"""Gera matriz/fixtures/example da lane w8-73-import8 (deterministico)."""
import copy
import hashlib
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def entry(origem, destino, acao="copiar"):
    s = sha(origem + "->" + destino)
    return {"origem": origem, "destino": destino, "sha256": s,
            "destino_sha256": s if acao == "skip_identico" else None,
            "acao": acao}


def example():
    entries = [
        entry("staging/73-w8-import8/tree/lab/swarm/w8-73-import8/"
              "import8_checker.py",
              "lab/swarm/w8-73-import8/import8_checker.py"),
        entry("staging/73-w8-import8/tree/docs/swarm/w8-73-import8.md",
              "docs/swarm/w8-73-import8.md"),
        entry("staging/73-w8-import8/tree/tests/"
              "test_swarm_w8_73_import8.py",
              "tests/test_swarm_w8_73_import8.py"),
        entry("staging/73-w1-import/tree/docs/swarm/w1-73-import.md",
              "docs/swarm/w1-73-import.md", "skip_identico"),
    ]
    return {
        "lane": "w8-73-import8", "kernel": "7.3", "flashable": False,
        "authorizes": False, "hw_evidence": 0, "preserved_dirs": 277,
        # soma conservada = 277 declarados; distribuicao ilustrativa do
        # plano, recontagem real e gate de revisao (ver docs da lane).
        "waves": {"w1": 50, "w2": 50, "w3": 50, "w4": 50, "w5": 30,
                  "w6": 25, "w7": 15, "w8": 7},
        "entries": entries,
        "totals": {"entradas": 4, "copiar": 3, "skip_identico": 1},
        "gate": "revisao humana do plano bijetivo antes de qualquer copia",
        "evidence": "entries origem/destino/sha256 + waves somando 277",
        "method": "conferir bijecao, conservacao e idempotencia offline",
    }


def fixtures():
    base = example()
    out = [{"name": "pass-plano-bijetivo", "expect": "PASS",
            "evidence": copy.deepcopy(base)}]

    def neg(name, fn):
        ev = copy.deepcopy(base)
        fn(ev)
        out.append({"name": name, "expect": "BLOCK", "evidence": ev})

    neg("fail-authorizes-true", lambda e: e.update(authorizes=True))
    neg("fail-authorizes-string", lambda e: e.update(authorizes="false"))
    neg("fail-authorizes-zero", lambda e: e.update(authorizes=0))
    neg("fail-flashable-true", lambda e: e.update(flashable=True))
    neg("fail-hw-um", lambda e: e.update(hw_evidence=1))
    neg("fail-hw-bool", lambda e: e.update(hw_evidence=True))
    neg("fail-preserved-276", lambda e: e.update(preserved_dirs=276))
    neg("fail-waves-soma", lambda e: e["waves"].update(w8=6))
    neg("fail-waves-negativa",
        lambda e: e["waves"].update(w7=-1, w8=23))
    neg("fail-waves-w8-vazia", lambda e: e["waves"].update(w7=22, w8=0))
    neg("fail-campo-extra", lambda e: e.update(extra=1))
    neg("fail-entries-vazias",
        lambda e: e.update(entries=[],
                           totals={"entradas": 0, "copiar": 0,
                                   "skip_identico": 0}))
    neg("fail-origem-duplicada",
        lambda e: e["entries"][1].update(origem=e["entries"][0]["origem"]))
    neg("fail-destino-duplicado",
        lambda e: e["entries"][1].update(
            destino=e["entries"][0]["destino"]))
    neg("fail-conteudo-duplicado",
        lambda e: e["entries"][1].update(sha256=e["entries"][0]["sha256"]))
    neg("fail-copiar-sobre-identico",
        lambda e: e["entries"][0].update(
            destino_sha256=e["entries"][0]["sha256"]))
    neg("fail-copiar-sobre-divergente",
        lambda e: e["entries"][0].update(destino_sha256=sha("outro")))
    neg("fail-skip-divergente",
        lambda e: e["entries"][3].update(destino_sha256=sha("outro")))
    neg("fail-skip-sem-destino",
        lambda e: e["entries"][3].update(destino_sha256=None))
    neg("fail-origem-escape",
        lambda e: e["entries"][0].update(origem="staging/../fora.py"))
    neg("fail-destino-fora-owns",
        lambda e: e["entries"][0].update(destino="drivers/x.c"))
    neg("fail-sha-curto",
        lambda e: e["entries"][0].update(sha256="abc123"))
    neg("fail-totals-divergem", lambda e: e["totals"].update(copiar=2))
    neg("fail-acao-invalida",
        lambda e: e["entries"][0].update(acao="sobrescrever"))
    neg("fail-sem-evidencia", lambda e: e.update(evidence=""))
    neg("fail-sem-gate", lambda e: e.update(gate="  "))
    neg("fail-kernel-errado", lambda e: e.update(kernel="6.6"))
    return out


def main():
    fx = fixtures()
    matriz = {
        "lane": "w8-73-import8", "kernel": "7.3", "flashable": False,
        "authorizes": False, "hw_evidence": 0, "preserved_dirs": 277,
        "eixo": "bijecao origem-destino + conservacao waves=277 + "
                "idempotencia no-clobber + conteudo sem duplicar",
        "diferenca_import_anterior": "w1-73-import inventariou snapshot "
                "(totais/sha/colisao); import8 valida o plano de copia "
                "idempotente, sem executar copia",
        "fixtures": len(fx),
        "fixtures_negativas": sum(1 for f in fx if f["expect"] == "BLOCK"),
        "teto": "PLANO_OFFLINE_VALIDO_PEDIR_REVISAO_IMPORT_PROIBIDO",
    }
    for name, obj in (("evidence.example.json", example()),
                      ("fixtures.json", {"fixtures": fx}),
                      ("matriz.json", matriz)):
        with open(os.path.join(HERE, name), "w", encoding="utf-8") as fh:
            json.dump(obj, fh, indent=2, ensure_ascii=False, sort_keys=True)
            fh.write("\n")


if __name__ == "__main__":
    main()
