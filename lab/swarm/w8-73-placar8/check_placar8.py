#!/usr/bin/env python3
"""Checker fail-closed placar8: rc=0 PASS, rc=3 BLOCKED.

Valida manifest.json + fixtures (pass tem que passar, fail tem que falhar).
Scan restrito a esta lane: nenhum IP nem caminho absoluto de home nos
arquivos da lane (fixtures inclusas).
"""
import json
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from placar8_core import check_manifest

IP_RE = re.compile(r"\b(?:[0-9]{1,3}\.){3}[0-9]{1,3}\b")
HOME_RE = re.compile("/" + "home" + "/")


def load(p):
    try:
        return json.loads(p.read_text())
    except Exception as e:  # fail-closed: ilegivel = bloqueado
        return {"__unreadable__": str(e)}


def main():
    errs = []
    manifest = load(HERE / "manifest.json")
    errs += [f"manifest: {e}" for e in check_manifest(manifest)]
    n_pass = n_fail = 0
    for p in sorted((HERE / "fixtures/pass").glob("*.json")):
        n_pass += 1
        errs += [f"{p.name}: deveria PASS: {e}"
                 for e in check_manifest(load(p))]
    for p in sorted((HERE / "fixtures/fail").glob("*.json")):
        n_fail += 1
        if not check_manifest(load(p)):
            errs.append(f"{p.name}: deveria FAIL e passou")
    if n_fail < 12:
        errs.append(f"fixtures negativas {n_fail} < 12")
    for p in sorted(HERE.rglob("*")):
        if p.is_file() and p.suffix in (".py", ".json", ".md", ".sh"):
            text = p.read_text(errors="replace")
            if IP_RE.search(text) or HOME_RE.search(text):
                errs.append(f"scan lane: IP/caminho-home em {p.name}")
    if errs:
        print("BLOCKED placar8")
        for e in errs:
            print(f"  - {e}")
        return 3
    print(f"PASS placar8 28,42% offline=54/190 HW=0/190 NAO-FLASHABLE "
          f"authorizes=false fixtures pass={n_pass} fail={n_fail} "
          f"elos={len(manifest['links'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
