#!/usr/bin/env python3
"""ci13 runner de shard fail-closed, executavel em 1-5min (NAO-FLASHABLE).

Fecha os verdes vacuos e o orcamento aberto da ci8:
- subprocesso isolado por arquivo, marcador com nonce via stdin
  (os._exit(0)/forge sem marcador reprova);
- async/generator rejeitado e skip nao conta (ci13_run_one.py);
- deadline global do shard (default 240s; +30s overhead <= 300s do job)
  alem do timeout por arquivo (default 60s): pior caso 36x60=2160s vira
  vermelho honesto no deadline, nao job morto sem evidencia;
- timeout mata o process-group inteiro (netos orfaos nao sobrevivem);
- shard vazio, zero testes, sintaxe quebrada em qualquer .py reprova.
Uso: ci13_run_shard.py <idx> <nshards> [--root .] [--deadline 240]
     [--per-file 60]   (tetos duros: deadline<=240, per-file<=60)
"""
import argparse
import ast
import os
import re
import secrets
import signal
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
MARKER = re.compile(r"^CI13_NONCE ([0-9a-f]{32}) executed=(\d+) "
                    r"skipped=(\d+) failed=(\d+)$", re.M)


def fail(msg):
    print(f"ci13 shard FAIL: {msg}", file=sys.stderr, flush=True)
    return 1


def run_one(path, root, timeout_s):
    nonce = secrets.token_hex(16)
    env = {k: v for k, v in os.environ.items()
           if k not in ("PYTHONPATH", "PYTHONOPTIMIZE", "PYTHONSTARTUP")}
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["PYTHONPATH"] = str(root)
    proc = subprocess.Popen(
        [sys.executable, "-B", str(HERE / "ci13_run_one.py"), str(path)],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT, text=True, cwd=root, env=env,
        start_new_session=True)
    try:
        out, _ = proc.communicate(input=nonce + "\n", timeout=timeout_s)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            proc.kill()
        out, _ = proc.communicate()
        return None, out, f"timeout {timeout_s:.1f}s (process-group morto)"
    marks = MARKER.findall(out)
    if proc.returncode != 0:
        return None, out, f"rc={proc.returncode}"
    if len(marks) != 1 or marks[0][0] != nonce:
        return None, out, "marcador nonce ausente/duplicado/forjado"
    executed, skipped, failed = (int(marks[0][1]), int(marks[0][2]),
                                 int(marks[0][3]))
    if executed == 0 or failed != 0:
        return None, out, f"executed={executed} failed={failed}"
    return (executed, skipped), out, None


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("idx", type=int)
    ap.add_argument("nshards", type=int)
    ap.add_argument("--root", default=".")
    ap.add_argument("--deadline", type=float, default=240)
    ap.add_argument("--per-file", type=float, default=60)
    args = ap.parse_args(argv[1:])
    if not 1 <= args.nshards <= 16 or not 0 <= args.idx < args.nshards:
        return fail("idx/nshards fora da faixa")
    if not 0 < args.deadline <= 240:
        return fail("deadline fora de (0,240]s: teto do orcamento ci13")
    if not 0 < args.per_file <= 60:
        return fail("per-file fora de (0,60]s")
    root = Path(args.root).resolve()
    if not root.is_dir():
        return fail(f"root ausente: {root}")
    start = time.monotonic()
    py_files = [p for p in sorted(root.rglob("*.py"))
                if ".git" not in p.parts and "__pycache__" not in p.parts]
    if not py_files:
        return fail("nenhum .py: check vacuo")
    for path in py_files:
        try:
            ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        except (SyntaxError, UnicodeDecodeError, OSError) as exc:
            return fail(f"sintaxe ilegivel em {path.relative_to(root)}: {exc}")
    tests = sorted((root / "tests").glob("test_*.py")) \
        if (root / "tests").is_dir() else []
    if not tests:
        return fail("nenhum tests/test_*.py: check vacuo")
    shard = [p for i, p in enumerate(tests) if i % args.nshards == args.idx]
    if not shard:
        return fail(f"shard {args.idx}/{args.nshards} vazio")
    total_executed = total_skipped = 0
    for path in shard:
        remaining = args.deadline - (time.monotonic() - start)
        if remaining <= 0:
            return fail(f"deadline global {args.deadline:.0f}s estourado "
                        f"antes de {path.name} (vermelho honesto, com evidencia)")
        print(f"ci13 [{args.idx}/{args.nshards}] {path.name}", flush=True)
        result, out, error = run_one(path, root,
                                     min(args.per_file, remaining))
        if error:
            sys.stdout.write(out)
            return fail(f"{path.name}: {error}")
        total_executed += result[0]
        total_skipped += result[1]
    elapsed = time.monotonic() - start
    print(f"ci13 shard {args.idx}/{args.nshards} OK arquivos={len(shard)} "
          f"executed={total_executed} skipped={total_skipped} "
          f"elapsed={elapsed:.1f}s NAO-FLASHABLE HW=0", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
