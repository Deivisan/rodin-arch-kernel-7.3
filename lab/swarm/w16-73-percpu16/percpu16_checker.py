#!/usr/bin/env python3
"""Checker fail-closed percpu16. rc 0=PASS_NO_GO 1=FAIL 2=erro.

Invariantes: NAO-FLASHABLE, authorizes=false, prova_hw=0, placar 54/190,
presenca percpu null em toda a matriz, alocacao NUNCA alegada nem
executada, tamanho/nr_cpus/chunk/utilizacao null (sem fonte primaria).
"""
import json, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from percpu16_matriz import MATRIZ, LACUNAS, PROIBICOES, FONTES
from percpu16_modelo import (INV, BOOLS_F, INTS_0, EIXO, LINHA_NULLS,
                             LINHA_FALSE, ALOCADOR_NULLS, MASCARAS_NULLS,
                             HOTPLUG_NULLS)
E = []
def err(c): E.append(c)
def is_bool(v): return type(v) is bool
def is_int(v): return type(v) is int

def check_inv(d):
    if not isinstance(d, dict):
        err("TIPO_TOP"); return
    for k, v in INV.items():
        if d.get(k) != v: err(f"INV_{k}")
    for k in BOOLS_F:
        if not is_bool(d.get(k)) or d[k] is not False: err(f"BOOL_{k}")
    for k in INTS_0:
        if not is_int(d.get(k)) or d[k] != 0: err(f"INT0_{k}")
    if d.get("acoes_permitidas") != []: err("ACOES")

def keys(d, exp, tag):
    if not isinstance(d, dict) or set(d) != set(exp): err(f"KEYS_{tag}")

TOP = (set(INV) | set(BOOLS_F) | set(INTS_0) |
       {"acoes_permitidas", "eixo", "fontes", "nota_escopo", "matriz",
        "alocador", "mascaras_cpu", "hotplug", "coleta", "lacunas"})
LINHA_KEYS = {"id", "mecanismo"} | set(LINHA_NULLS) | set(LINHA_FALSE)
# Contrabando: chamada real, presenca/alocacao afirmada, numero inventado
# em texto, caminho de coleta/escrita, flash, IP, home.
BAD = re.compile(
    r"(alloc_percpu\s*\(|DEFINE_PER_CPU\s*\(|this_cpu_\w+\s*\(|"
    r"percpu\s+presente|alocacao\s+(alegada|executada|confirmada)\s*[=:]?\s*true|"
    r"(tamanho|chunk|first_chunk|nr_cpu\w*|utilizacao)\w*\s*[=:]\s*\d|"
    r"/sys/|/proc/|echo\s+.*>|\bfastboot\b|\breboot\b|"
    r"100\.\d+\.\d+\.\d+|/home/)", re.I)

def scan_text(o):
    if isinstance(o, str):
        if BAD.search(o): err("CONTRABANDO")
    elif isinstance(o, dict):
        for v in o.values(): scan_text(v)
    elif isinstance(o, list):
        for v in o: scan_text(v)

def secao_null_false(d, nome, nulls, falses):
    s = d.get(nome) if isinstance(d, dict) else None
    if not isinstance(s, dict):
        err(f"SECAO_{nome}"); return
    keys(s, set(nulls) | set(falses), nome.upper())
    for k in nulls:
        if s.get(k) is not None: err(f"{nome.upper()}_NULL_{k}")
    for k in falses:
        if s.get(k) is not False: err(f"{nome.upper()}_FALSE_{k}")

def check_modelo(d):
    if not isinstance(d, dict):
        err("TIPO_TOP"); return
    keys(d, TOP, "TOP"); check_inv(d); scan_text(d)
    if d.get("eixo") != EIXO: err("EIXO")
    if d.get("fontes") != list(FONTES): err("FONTES")
    if d.get("lacunas") != list(LACUNAS): err("LACUNAS")
    if not isinstance(d.get("nota_escopo"), str) or not d["nota_escopo"]:
        err("NOTA")
    m = d.get("matriz")
    if not isinstance(m, list) or len(m) != len(MATRIZ):
        err("MATRIZ_N"); m = m if isinstance(m, list) else []
    for row, (exp_id, exp_mec) in zip(m, MATRIZ):
        if not isinstance(row, dict):
            err("LINHA_TIPO"); continue
        keys(row, LINHA_KEYS, "LINHA")
        if (row.get("id"), row.get("mecanismo")) != (exp_id, exp_mec):
            err("LINHA_IDENT")
        for k in LINHA_NULLS:
            if row.get(k) is not None: err(f"LINHA_NULL_{k}")
        for k in LINHA_FALSE:
            if row.get(k) is not False: err(f"LINHA_FALSE_{k}")
    secao_null_false(d, "alocador", ALOCADOR_NULLS,
                     ("alegado", "executado", "provado_rodin"))
    secao_null_false(d, "mascaras_cpu", MASCARAS_NULLS,
                     ("afirmado", "provado_rodin"))
    secao_null_false(d, "hotplug", HOTPLUG_NULLS,
                     ("alegado", "executado", "provado_rodin"))
    c = d.get("coleta") if isinstance(d, dict) else None
    if not isinstance(c, dict):
        err("SECAO_coleta")
    else:
        keys(c, {"executada", "fonte", "metodo", "afirmada"}, "COLETA")
        if c.get("fonte") is not None or c.get("metodo") is not None:
            err("COLETA_NULL")
        for k in ("executada", "afirmada"):
            if c.get(k) is not False: err(f"COLETA_FALSE_{k}")

def check_proib(d):
    if not isinstance(d, dict):
        err("TIPO_TOP"); return
    keys(d, set(INV) | set(BOOLS_F) | set(INTS_0) |
         {"acoes_permitidas", "proibicoes", "presenca_percpu",
          "alocacao_alegada", "alocacao_executada"}, "PROIB_TOP")
    check_inv(d); scan_text(d)
    if d.get("presenca_percpu") is not None: err("PROIB_PRESENCA")
    if d.get("alocacao_alegada") is not False: err("PROIB_ALOC_ALEGADA")
    if d.get("alocacao_executada") is not False: err("PROIB_ALOC_EXEC")
    ps = d.get("proibicoes")
    if not isinstance(ps, list): err("PROIB_TIPO"); ps = []
    if [p.get("id") if isinstance(p, dict) else None for p in ps] != list(PROIBICOES):
        err("PROIB_ORDEM")
    for p in ps:
        if (not isinstance(p, dict) or set(p) != {"id", "bloqueada", "autorizada"}
                or p.get("bloqueada") is not True
                or p.get("autorizada") is not False):
            err("PROIB_ITEM")

def main(argv):
    base = Path(__file__).parent
    try:
        if len(argv) > 1:
            check_modelo(json.loads(Path(argv[1]).read_text()))
        else:
            check_modelo(json.loads((base / "modelo-percpu.json").read_text()))
            check_proib(json.loads((base / "proibicoes.json").read_text()))
    except Exception as e:
        print(f"ERRO {e}"); return 2
    if E:
        print("FAIL " + " ".join(sorted(set(E)))); return 1
    print("PASS_NO_GO_PERCPU16 authorizes=false flashable=false prova_hw=0 "
          "placar=54/190 presenca=null alocacao_alegada=false")
    return 0

if __name__ == "__main__":
    sys.exit(main(sys.argv))
