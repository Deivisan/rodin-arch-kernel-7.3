#!/usr/bin/env python3
"""Runner de shard Python fail-closed da lane w5-73-ci5 (7.3).

Por que existe (medido em 2026-12-26 no repo 7.3): o job python da
proposta ci4 rodava ``unittest discover`` completo num job so --
1086 casos, nao terminou em 90s locais, 6 erros de loader e 18
arquivos pytest-style (sem TestCase) que o unittest executa como
zero testes. Modulos genericos repetidos nas lanes (checker.py x21,
matrix.py x11) ainda poluem sys.modules num processo unico.

Este runner: (1) ast.parse em todo .py (sintaxe, sem bytecode);
(2) atribui tests/test_*.py ordenados round-robin ao shard
(idx % total), shard vazio reprova; (3) cada arquivo roda em
subprocesso isolado com timeout proprio, executando TestCase E
funcoes plain ``test_*`` sem argumentos; (4) arquivo com zero
testes executados, rc!=0 ou timeout reprova o shard -- rc nunca
mascarado, progresso impresso por arquivo (flush).

Uso: ci5_run_shard.py <idx> <total> [raiz]   (total 1..8)
     ci5_run_shard.py --one <arquivo>       (interno, 1 arquivo)
NAO-FLASHABLE: so le e executa testes offline do repo.
"""
import ast
import importlib.util
import inspect
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PER_FILE_TIMEOUT = 60


def shard_files(files, idx, total):
    """Round-robin deterministico; uniao dos shards = todos, sem repetir."""
    return [f for i, f in enumerate(files) if i % total == idx]


def collect(root):
    root = Path(root)
    tests = sorted((root / "tests").glob("test_*.py"))
    pys = sorted(p for p in root.rglob("*.py") if ".git" not in p.parts)
    return tests, pys


def run_one(path):
    """Executa 1 arquivo de teste; retorna (executados, falhas)."""
    path = Path(path)
    name = "ci5_one_" + path.stem
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        return 0, [f"{path.name}: spec de import invalida"]
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    try:
        spec.loader.exec_module(mod)
    except BaseException as exc:  # erro de import = falha, nunca zero verde
        return 0, [f"{path.name}: import {exc.__class__.__name__}: {exc}"]
    falhas = []
    executados = 0
    suite = unittest.TestLoader().loadTestsFromModule(mod)
    n_case = suite.countTestCases()
    if n_case:
        result = unittest.TextTestRunner(verbosity=0).run(suite)
        executados += result.testsRun
        for test, _tb in result.failures + result.errors:
            falhas.append(f"{path.name}: {test}")
        if result.testsRun != n_case:
            falhas.append(f"{path.name}: rodou {result.testsRun}/{n_case}")
    for attr in sorted(dir(mod)):
        if not attr.startswith("test_"):
            continue
        fn = getattr(mod, attr)
        if not inspect.isfunction(fn) or fn.__module__ != name:
            continue
        params = [p for p in inspect.signature(fn).parameters.values()
                  if p.default is inspect.Parameter.empty
                  and p.kind in (p.POSITIONAL_ONLY, p.POSITIONAL_OR_KEYWORD)]
        executados += 1
        # Unica fixture suportada: tmp_path (a unica usada nas lanes
        # pytest-style, medido); outra qualquer reprova, nao skipa.
        if [q.name for q in params] not in ([], ["tmp_path"]):
            falhas.append(f"{path.name}: {attr} exige argumentos "
                          f"{[q.name for q in params]} "
                          "(fixture nao suportada = falha, nao skip)")
            continue
        try:
            if params:
                with tempfile.TemporaryDirectory() as td:
                    fn(Path(td))
            else:
                fn()
        except BaseException as exc:
            falhas.append(f"{path.name}: {attr} "
                          f"{exc.__class__.__name__}: {exc}")
    return executados, falhas


def run_shard(idx, total, root=".", per_file_timeout=PER_FILE_TIMEOUT):
    """Retorna lista de erros; vazia = shard verde de verdade."""
    errs = []
    if not (isinstance(idx, int) and isinstance(total, int)
            and 1 <= total <= 8 and 0 <= idx < total):
        return [f"shard invalido idx={idx!r} total={total!r} (total 1..8)"]
    tests, pys = collect(root)
    if not tests:
        return ["zero arquivos tests/test_*.py (check vacuo proibido)"]
    if not pys:
        return ["zero arquivos .py (check vacuo proibido)"]
    for p in pys:
        try:
            ast.parse(p.read_text(encoding="utf-8"), filename=str(p))
        except (SyntaxError, UnicodeDecodeError, OSError) as exc:
            errs.append(f"sintaxe: {p}: {exc.__class__.__name__}")
    mine = shard_files(tests, idx, total)
    if not mine:
        errs.append(f"shard {idx}/{total} vazio com {len(tests)} arquivos "
                    "(shard vazio verde proibido)")
        return errs
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    total_executados = 0
    for f in mine:
        try:
            proc = subprocess.run(
                [sys.executable, "-B", str(Path(__file__).resolve()),
                 "--one", str(f)],
                capture_output=True, text=True,
                timeout=per_file_timeout, env=env)
        except subprocess.TimeoutExpired:
            errs.append(f"{f.name}: timeout {per_file_timeout}s por arquivo")
            print(f"FAIL {f.name} timeout", flush=True)
            continue
        out = (proc.stdout + proc.stderr).strip()
        print(out if out else f"FAIL {f.name} sem saida do runner",
              flush=True)
        if proc.returncode != 0:
            errs.append(f"{f.name}: rc={proc.returncode}")
        for line in out.splitlines():
            if line.startswith("CI5_ONE executados="):
                total_executados += int(line.split("=", 1)[1].split()[0])
    if total_executados == 0:
        errs.append("shard executou zero testes no total (verde vacuo)")
    print(f"CI5_SHARD {idx}/{total} arquivos={len(mine)} "
          f"executados={total_executados} erros={len(errs)}", flush=True)
    return errs


def main(argv):
    if len(argv) >= 2 and argv[1] == "--one":
        if len(argv) != 3:
            print("uso: ci5_run_shard.py --one <arquivo>", file=sys.stderr)
            return 2
        executados, falhas = run_one(argv[2])
        print(f"CI5_ONE executados={executados} arquivo={Path(argv[2]).name}",
              flush=True)
        for f in falhas:
            print(f"  FALHA {f}", flush=True)
        if executados == 0:
            print("  FALHA zero testes executados no arquivo", flush=True)
            return 1
        return 1 if falhas else 0
    if len(argv) not in (3, 4) or not argv[1].isdigit() \
            or not argv[2].isdigit():
        print("uso: ci5_run_shard.py <idx> <total> [raiz]", file=sys.stderr)
        return 2
    errs = run_shard(int(argv[1]), int(argv[2]),
                     argv[3] if len(argv) == 4 else ".")
    for e in errs:
        print(f"FAIL {e}", file=sys.stderr)
    return 1 if errs else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
