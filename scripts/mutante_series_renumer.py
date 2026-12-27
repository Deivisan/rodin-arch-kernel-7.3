#!/usr/bin/env python3
"""Mutantes em memoria (check_data): limpa passa; defeito reprova."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from check_series_renumer import check_data

H = "a" * 40


def patch(subject, frm=H, body="x"):
    return (f"From {frm} Mon Sep 17 00:00:00 2001\nFrom: A <a@a>\n"
            f"Subject: {subject}\n\n---\n{body}\n")


def fixture(files, series):
    return {n: c.encode() for n, c in files.items()}, series


CLEAN = {
    "0001-a.patch": patch("[PATCH 1/2] alpha", "a" * 40),
    "0002-b.patch": patch("[PATCH 2/2] beta", "b" * 40, "y"),
}
CASES = [
    ("limpa", CLEAN, ["0001-a.patch", "0002-b.patch"], None),
    # renumerada: copia byte-identica sob outro numero (base passaria)
    ("copia-renumerada-conteudo",
     {**CLEAN, "0003-a-copia.patch": CLEAN["0001-a.patch"]},
     ["0001-a.patch", "0002-b.patch", "0003-a-copia.patch"], "conteudo"),
    # re-export: mesmo Subject, corpo/data diferentes
    ("mesmo-subject",
     {**CLEAN, "0003-a2.patch": patch("[PATCH 3/3] alpha", "c" * 40, "z")},
     ["0001-a.patch", "0002-b.patch", "0003-a2.patch"], "subject"),
    # mesmo commit, Subject editado
    ("mesmo-from-hash",
     {**CLEAN, "0003-a3.patch": patch("[PATCH 3/3] alpha v2", "a" * 40, "w")},
     ["0001-a.patch", "0002-b.patch", "0003-a3.patch"], "from-hash"),
    ("numero-duplicado",
     {**CLEAN, "0002-c.patch": patch("[PATCH 2/2] gama", "d" * 40)},
     ["0001-a.patch", "0002-b.patch"], "duplicado 0002"),
    ("orfao", CLEAN, ["0001-a.patch"], "orfao"),
    ("buraco-ordem",
     {**CLEAN, "0003-c.patch": patch("[PATCH 3/3] gama", "e" * 40, "q")},
     ["0003-c.patch", "0001-a.patch"], "buraco/fora de ordem"),
    ("listado-inexistente", CLEAN,
     ["0001-a.patch", "0002-b.patch", "0003-falta.patch"], "sem arquivo"),
    ("vazio", {**CLEAN, "0002-b.patch": ""},
     ["0001-a.patch", "0002-b.patch"], "vazio"),
    ("denominador-menor",
     {**CLEAN, "0002-b.patch": patch("[PATCH 2/1] beta", "b" * 40, "y")},
     ["0001-a.patch", "0002-b.patch"], "denominador"),
]

fails = 0
for label, files, series, expect in CASES:
    errors = check_data(*fixture(files, series))
    if expect is None:
        ok = errors == []
    else:
        ok = any(expect in e for e in errors)
    print(f"{'PASS' if ok else 'FAIL'} {label}: {errors}")
    fails += 0 if ok else 1
print(f"MUTANTE {'PASS' if not fails else 'FAIL'} ({len(CASES)-fails}/{len(CASES)})")
sys.exit(1 if fails else 0)
