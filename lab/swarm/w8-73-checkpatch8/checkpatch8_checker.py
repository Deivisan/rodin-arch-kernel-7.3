#!/usr/bin/env python3
"""Checker fail-closed w8-73-checkpatch8 (offline, stdlib).

Valida os 3 documentos da lane e os cenarios sinteticos de ratchet em
fixtures/ (pass = sem regressao sintetica; fail = regressao/waiver
invalido/baseline inventada). PASS aqui nunca autoriza load/flash/
merge nem prova HW: authorizes=false, hw=0, NAO-FLASHABLE sempre.
Uso: checkpatch8_checker.py  (rc 0 PASS, 1 FAIL, 2 erro)
"""
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from checkpatch8_model import HERE, check_bundle, load_bundle
from checkpatch8_ratchet import avaliar_ratchet


def main():
    try:
        erros = check_bundle(load_bundle())
        fixtures = sorted((HERE / "fixtures").glob("*.json"))
    except Exception as exc:  # erro de leitura/parse: rc 2, nunca PASS
        print(f"ERRO_LEITURA: {exc}")
        return 2
    negativas = 0
    if len(fixtures) < 12:
        erros.append(f"fixtures < 12: {len(fixtures)}")
    for caminho in fixtures:
        try:
            claim = json.loads(caminho.read_text())
        except Exception as exc:
            erros.append(f"fixture {caminho.name}: parse {exc}")
            continue
        espera = claim.get("espera")
        if espera == "fail":
            negativas += 1
        got = avaliar_ratchet(claim)
        ok = (not got) if espera == "pass" else bool(got)
        print(f"{'OK  ' if ok else 'FAIL'} fixture {caminho.name}: {got or 'sem erros'}")
        if not ok:
            erros.append(f"fixture {caminho.name}: esperava {espera}")
    if negativas < 12:
        erros.append(f"fixtures negativas < 12: {negativas}")
    for erro in erros:
        print("ERRO:", erro)
    print(
        "RESULTADO:",
        "FAIL" if erros else
        f"PASS_NO_GO (ratchet proposto, baseline ausente, {len(fixtures)} fixtures"
        f"/{negativas} negativas, hw=0, authorizes=false, NAO-FLASHABLE)",
    )
    return 1 if erros else 0


if __name__ == "__main__":
    sys.exit(main())
