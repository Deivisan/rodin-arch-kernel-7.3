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
# pin 2044/55 medido (2043/54 + gate UFS no defconfig +
# fragmento ufs-mt6899); era 2040/54 noite-0400.
findings, stats = gate.audit(BASE)
check("base-5579580-pass", not findings, f"findings={findings}")
check("base-contagens", stats["defconfig_syms"] == 2080 # +2 pins off ff917a2 (RODIN_GNSS/CONNSYS_WIFI_BT)
      and stats["fragments"] == 64, str(stats))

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

# Parser unico: quase-not-set/valor invalido/fonte paralela
# escapavam nos tres gates (medido em 71ab07c).
check("mutante-quase-not-set",
      bool(mutant(append("rodin_defconfig",
                         "# CONFIG_INPUT is not set \n"))))
check("mutante-valor-invalido",
      bool(mutant(append("rodin-73-usb.config",
                         "CONFIG_RODIN_MUTANTE=maybe\n"))))


def fonte_desconhecida(cfg):
    (cfg / "extra.config").write_text("# CONFIG_INPUT is not set\n")


check("mutante-fonte-desconhecida", bool(mutant(fonte_desconhecida)))

# Lane45: inventario + orfaos. Root parcial de mutant() nao tem
# scripts/workflows, entao orfandade nao e avaliada la; aqui o
# dict _files carrega configs+scripts+workflows da base real.
def files_dict():
    out = {}
    for sub in (CFG, "scripts", ".github/workflows"):
        for p in sorted((BASE / sub).rglob("*")):
            if p.is_file():
                try:
                    out[p.relative_to(BASE).as_posix()] = \
                        p.read_text(encoding="utf-8")
                except (OSError, UnicodeDecodeError):
                    continue
    return out


base_files = files_dict()
fd, st = gate.audit(BASE, _files=base_files)
check("lane45-inventario-orfaos-avaliados",
      not fd and st["orfaos_avaliados"]
      and len(st["inventario"]) == 64
      and all(n >= 0 for _, n, _ in st["inventario"]),
      f"findings={fd}")


def files_mutant(mutate):
    import copy
    f2 = copy.deepcopy(base_files)
    mutate(f2)
    return gate.audit(BASE, _files=f2)[0]


check("mutante-lane45-orfao-novo", any(
    "fragmento orfao" in x for x in files_mutant(lambda f: f.__setitem__(
        f"{CFG}/rodin-73-mutante-orfa.config",
        "CONFIG_ARCH_MEDIATEK=y\n"))))
check("mutante-lane45-malformada-fragmento", any(
    "linha malformada" in x for x in files_mutant(lambda f: f.__setitem__(
        f"{CFG}/rodin-73-usb.config",
        f[f"{CFG}/rodin-73-usb.config"]
        + "CONFIG_RODIN_MUTANTE_L45\n"))))
# alsa-ext saiu da allowlist (ganhou referencia real em
# check-rodin-defconfig-regen.py); mutantes usam apmixedsys,
# orfao allowlist vigente, p/ seguir provando os dois FAILs.
check("mutante-lane45-allowlist-so-frag", any(
    "allowlist de orfaos invalida" in x
    for x in files_mutant(lambda f: f.__setitem__(
        f"{CFG}/rodin-73-apmixedsys.config",
        f[f"{CFG}/rodin-73-apmixedsys.config"]
        + "CONFIG_RODIN_MUTANTE_L45=y\n"))))
check("mutante-lane45-allowlist-obsoleta", any(
    "allowlist de orfaos obsoleta" in x
    for x in files_mutant(lambda f: f.__setitem__(
        "scripts/check-mutante-l45.py",
        'FRAG = "rodin-73-apmixedsys.config"\n'))))
# Referencia falsa: comentario/docstring nao e dono. Fragmento
# novo citado so em prosa segue orfao (antes passava); citado em
# string de codigo, nao e orfao.
def _orfao_com_citacao(texto):
    def mut(f):
        f[f"{CFG}/rodin-73-mutante-orfa.config"] = \
            "CONFIG_ARCH_MEDIATEK=y\n"
        f["scripts/check-mutante-l45.py"] = texto
    return files_mutant(mut)


check("mutante-orfao-so-comentario", any(
    "fragmento orfao" in x for x in _orfao_com_citacao(
        "# cita rodin-73-mutante-orfa.config\n")))
check("mutante-orfao-so-docstring", any(
    "fragmento orfao" in x for x in _orfao_com_citacao(
        '"""cita rodin-73-mutante-orfa.config"""\n')))
check("controle-orfao-string-codigo", not any(
    "fragmento orfao" in x for x in _orfao_com_citacao(
        'FRAG = "rodin-73-mutante-orfa.config"\n')))

print(f"{sum(results)}/{len(results)} testes PASS")
sys.exit(0 if all(results) else 1)
