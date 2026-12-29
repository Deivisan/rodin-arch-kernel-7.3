#!/usr/bin/env python3
"""Credito de celula do placar 7.3 rodin: fail-closed (NAO-FLASHABLE, HW=0).

Placar honesto @04c4667: provado 162/190, teto defensavel 166/190
(169/190 nao ratificado: 3 celulas doc do lote A falham a regra 2), HW 0/190.
Celula creditada exige TODOS: artefato real na main (arquivo nao-vazio sob
--root), sha == main_sha exato de 40 hex (curto/prefixo/vazio reprova),
CI 7/7 completed/success no MESMO sha, reauditoria nomeada. Teto (166)
nunca e provado: provado > PROVADO_MAX reprova ate reauditoria subir a
constante no mesmo commit da prova. Celula tipo hw reprova enquanto HW=0
(sem prova de hardware, nenhum credito HW). So stdlib.

Uso: python3 scripts/check-rodin-ledger-credito.py --ledger claim.json [--root .]
claim = {provado, teto, hw, main_sha, celulas: [{celula, tipo, artefato,
         sha, reauditoria}], ci: [{name, status, conclusion, head_sha}]}
"""
import argparse
import json
import pathlib
import re
import sys

TOTAL, PROVADO_MAX, TETO_MAX = 190, 162, 166  # 169 nao ratificado (regra 2)
EXPECTED = ["ci-apply-check", "ci-build", "ci-dtbs", "ci-guardas",
            "ci-testes-a", "ci-testes-b", "qemu-smoke"]
_SHA40 = re.compile(r"^[0-9a-f]{40}$")
_CELULA = re.compile(r"^[a-z0-9][a-z0-9-]*:[a-z0-9][a-z0-9-]*$")


def validar(claim, root="."):
    """Lista de erros; vazia = credito valido. Nunca credita por omissao."""
    erros = []
    if not isinstance(claim, dict):
        return ["claim nao e objeto"]
    main_sha = claim.get("main_sha")
    if not _SHA40.match(str(main_sha)):
        erros.append(f"main_sha nao-40hex exato: {main_sha!r}")
        main_sha = None
    provado, teto, hw = claim.get("provado"), claim.get("teto"), claim.get("hw")
    celulas = claim.get("celulas")
    if not isinstance(celulas, list):
        return erros + ["celulas nao e lista"]
    if hw != 0:
        erros.append(f"hw != 0 (NAO-FLASHABLE): {hw!r}")
    if not isinstance(provado, int) or isinstance(provado, bool):
        erros.append(f"provado nao-inteiro: {provado!r}")
    else:
        if provado != len(celulas):
            erros.append(f"provado {provado} != celulas itemizadas {len(celulas)}")
        if provado > PROVADO_MAX:
            erros.append(f"provado {provado} > {PROVADO_MAX}: teto {TETO_MAX} "
                         "nao e provado (exige reauditoria + subir constante)")
        if not 0 <= provado <= TOTAL:
            erros.append(f"provado fora de 0..{TOTAL}: {provado}")
    if not isinstance(teto, int) or isinstance(teto, bool) \
            or not (isinstance(provado, int) and provado <= teto <= TETO_MAX):
        erros.append(f"teto invalido (provado<=teto<={TETO_MAX}): {teto!r}")
    vistas = set()
    raiz = pathlib.Path(root).resolve()
    for e in celulas:
        if not isinstance(e, dict) or set(e) != {"celula", "tipo", "artefato",
                                                "sha", "reauditoria"}:
            erros.append(f"celula fora do schema: {e!r}")
            continue
        nome = str(e["celula"])
        if not _CELULA.match(nome):
            erros.append(f"celula invalida: {nome!r}")
        if nome in vistas:
            erros.append(f"celula duplicada: {nome}")
        vistas.add(nome)
        if e["tipo"] != "offline":
            erros.append(f"{nome}: tipo {e['tipo']!r} sem prova HW (HW=0)")
        if main_sha is None or e["sha"] != main_sha:
            erros.append(f"{nome}: sha {e['sha']!r} != main_sha exato "
                         "(curto/prefixo/outro reprova)")
        if not str(e["reauditoria"]).strip():
            erros.append(f"{nome}: reauditoria vazia")
        art = pathlib.Path(str(e["artefato"]))
        alvo = (raiz / art).resolve()
        if art.is_absolute() or raiz not in alvo.parents \
                or not alvo.is_file() or alvo.stat().st_size == 0:
            erros.append(f"{nome}: artefato fora/ausente/vazio na main: "
                         f"{e['artefato']!r}")
    ci = claim.get("ci")
    if not isinstance(ci, list):
        erros.append("ci nao e lista")
    else:
        nomes = [r.get("name") for r in ci if isinstance(r, dict)]
        if sorted(nomes) != sorted(EXPECTED) or len(nomes) != len(ci):
            erros.append(f"CI nao e exatamente 7/7 {EXPECTED}: {nomes}")
        for r in ci:
            if not isinstance(r, dict):
                continue
            if r.get("status") != "completed" or r.get("conclusion") != "success":
                erros.append(f"CI {r.get('name')}: nao completed/success")
            if main_sha is None or r.get("head_sha") != main_sha:
                erros.append(f"CI {r.get('name')}: head_sha {r.get('head_sha')!r} "
                             "!= main_sha exato (mesmo SHA exigido)")
    return erros


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--ledger", required=True, help="claim JSON de credito")
    ap.add_argument("--root", default=".", help="raiz da main (artefatos)")
    a = ap.parse_args(argv)
    try:
        claim = json.loads(pathlib.Path(a.ledger).read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, ValueError) as e:
        print(f"FAIL ledger ilegivel (fail-closed): {e}")
        return 1
    erros = validar(claim, a.root)
    if erros:
        for e in erros:
            print(f"FAIL {e}")
        return 1
    print(f"OK ledger-credito: provado {claim['provado']}/{TOTAL} "
          f"teto {claim['teto']}/{TOTAL} HW=0 CI 7/7 @{claim['main_sha'][:7]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
