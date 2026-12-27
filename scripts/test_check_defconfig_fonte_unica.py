#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Testes do gate fonte-unica sobre a base 5579580 + mutantes. HW=0.

Uso: python3 test_check_defconfig_fonte_unica.py [raiz-da-base]
Default: ../base relativo a este arquivo. Exit 0 = tudo PASS.
"""
import importlib.util
import pathlib
import shutil
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location(
    "gate", HERE / "check-defconfig-fonte-unica.py")
gate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gate)
BASE = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else (HERE.parent / "base" if (HERE.parent / "base").is_dir() else HERE.parent)
CFG = "arch/arm64/configs"

results = []


def check(name, cond, detail=""):
    results.append(cond)
    print(f"{'PASS' if cond else 'FAIL'} {name} {detail}")


def mutant(mutate):
    """Copia base p/ tmp, aplica mutate(cfg_dir), devolve findings."""
    with tempfile.TemporaryDirectory() as td:
        root = pathlib.Path(td)
        shutil.copytree(BASE / CFG, root / CFG)
        mutate(root / CFG)
        return gate.audit(root)[0]


def append(name, text):
    def f(cfg):
        with open(cfg / name, "a") as fh:
            fh.write(text)
    return f


# 1. Base real 5579580 + lotes 2112/4lanes passa limpa (sem DEBT);
# pin 2039/53: -2 FOCALTECH_TOUCH/MTK_CCCI fragmento-only; era 2041: 2035 lane04 +1 CHARGER_MT6363_RODIN (noite-0142)
# +1 simbolo lote 0042 +4 dobrados so-no-fragmento (integrador
# noite-0212); fragmentos 51->53 no lote 0042.
findings, stats = gate.audit(BASE)
check("base-5579580-pass", not findings, f"findings={findings}")
check("base-contagens", stats["defconfig_syms"] == 2039
      and stats["fragments"] == 53, str(stats))

# 2. Idempotencia explicita: 2a passagem diff vazio.
text = (BASE / CFG / "rodin_defconfig").read_text()
f1 = []
canon1 = gate.serialize(gate.parse(text, "d", f1))
f2 = []
canon2 = gate.serialize(gate.parse(canon1, "c", f2))
check("idempotencia-2a-passagem", canon1 == canon2 and not f1 and not f2)

# 3-8. Mutantes: todos tem que FAIL.
check("mutante-duplicado-mesmo-valor",
      bool(mutant(append("rodin_defconfig", "CONFIG_INPUT=y\n"))))
check("mutante-conflito-y-vs-not-set",
      bool(mutant(append("rodin_defconfig",
                         "# CONFIG_INPUT is not set\n"))))
check("mutante-n-literal",
      bool(mutant(append("rodin_defconfig", "CONFIG_RODIN_MUTANTE=n\n"))))
check("mutante-malformado",
      bool(mutant(append("rodin_defconfig", "CONFIG_RODIN_MUTANTE\n"))))
check("mutante-fragmento-vs-defconfig",
      bool(mutant(append("rodin-73-usb.config",
                         "# CONFIG_INPUT is not set\n"))))


def frag_vs_frag(cfg):
    (cfg / "rodin-73-usb.config").open("a").write("CONFIG_RODIN_MUTANTE=y\n")
    (cfg / "rodin-73-wifi-bt.config").open("a").write(
        "# CONFIG_RODIN_MUTANTE is not set\n")


check("mutante-fragmento-vs-fragmento", bool(mutant(frag_vs_frag)))

print(f"{sum(results)}/{len(results)} testes PASS")
sys.exit(0 if all(results) else 1)
