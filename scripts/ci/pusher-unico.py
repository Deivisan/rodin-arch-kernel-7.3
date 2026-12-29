#!/usr/bin/env python3
"""Pusher unico da main (rodin 7.3, NAO-FLASHABLE, HW=0).

Problema (estudo lane7/metodologia2): rajada de pushes do swarm com
intervalo menor que o build faz a concurrency por workflow+ref
manter so 1 run pendente por grupo -- runs de SHAs intermediarios
sao cancelados/substituidos e nenhum SHA fecha terminal 7/7; o
placar nunca credita. Correcao operacional, sem tocar workflow:
UM pusher por vez (flock exclusivo, fail-fast) que so libera o
lock depois que os 7 workflows canonicos do MESMO SHA chegam a
terminal. Quem chega com lock ocupado sai 75 (EX_TEMPFAIL) sem
pushar -- enfileira o lote p/ o proximo ciclo, nao fura a fila.

7 canonicos (push na main): ci-apply-check, ci-build, ci-dtbs,
ci-guardas, ci-testes-a, ci-testes-b, qemu-smoke. kernel-d8 e
kernel-modal sao dispatch-only e NAO contam no 7/7.

Uso:
  pusher-unico.py [--repo-dir .] [--sha HEAD] [--lock PATH]
                  [--timeout 3600] [--poll 30] [--sem-push]
                  [--gh gh] [--runs-json ARQ]  (fixture offline)
Padrao: git push origin HEAD:main (nunca --force) e espera 7/7.
--sem-push: so espera o SHA dado (integrador ja pushou / teste).
Exit: 0=7/7 success; 1=terminal nao-success ou timeout;
      75=lock ocupado por outro pusher; 2=uso/erro de consulta.
Stdlib apenas. Zero flash/reboot/UFS.
"""
import argparse
import fcntl
import json
import subprocess
import sys
import time
from pathlib import Path

WORKFLOWS_7 = (
    "ci-apply-check", "ci-build", "ci-dtbs", "ci-guardas",
    "ci-testes-a", "ci-testes-b", "qemu-smoke",
)
TERMINAL_OK = "success"


def avalia(runs, sha):
    """(estado, detalhe) do 7/7 p/ sha. estado: ok|fail|espera.

    Ultimo run por workflow (maior databaseId) manda: re-run
    substitui cancelado/falho anterior do mesmo SHA. Run de outro
    SHA e workflow fora dos 7 sao ignorados (rajada nao credita).
    Terminal nao-success = fail imediato (cancelado por rajada nao
    vira success esperando; so re-run/dispatch novo muda, e ele
    apareceria como run mais novo). Ausente/nao-terminal = espera.
    """
    ultimo = {}
    for r in runs:
        nome = r.get("workflowName")
        if nome not in WORKFLOWS_7 or r.get("headSha") != sha:
            continue
        if nome not in ultimo or r.get("databaseId", 0) > ultimo[nome].get("databaseId", 0):
            ultimo[nome] = r
    detalhe = {}
    for nome in WORKFLOWS_7:
        r = ultimo.get(nome)
        if r is None:
            detalhe[nome] = "ausente"
        elif r.get("status") != "completed":
            detalhe[nome] = r.get("status") or "?"
        else:
            detalhe[nome] = r.get("conclusion") or "?"
    if all(v == TERMINAL_OK for v in detalhe.values()):
        return "ok", detalhe
    mortos = {k: v for k, v in detalhe.items()
              if v not in (TERMINAL_OK, "ausente", "queued",
                           "in_progress", "pending", "waiting",
                           "requested")}
    if mortos:
        return "fail", detalhe
    return "espera", detalhe


def consulta_gh(gh, repo_slug, sha):
    cmd = [gh, "run", "list", "--commit", sha, "--limit", "100",
           "--json", "workflowName,headSha,status,conclusion,databaseId"]
    if repo_slug:
        cmd += ["-R", repo_slug]
    p = subprocess.run(cmd, capture_output=True, text=True)
    if p.returncode != 0:
        raise RuntimeError(f"gh run list rc={p.returncode}: {p.stderr.strip()[:300]}")
    return json.loads(p.stdout or "[]")


def espera_7de7(sha, timeout, poll, busca, dorme=time.sleep,
                agora=time.monotonic, log=print):
    """Poll ate terminal 7/7 mesmo SHA. Retorna (rc, detalhe)."""
    limite = agora() + timeout
    while True:
        estado, detalhe = avalia(busca(), sha)
        resumo = " ".join(f"{k}={v}" for k, v in detalhe.items())
        log(f"[pusher] {sha[:7]} {estado}: {resumo}")
        if estado == "ok":
            return 0, detalhe
        if estado == "fail":
            return 1, detalhe
        if agora() + poll > limite:
            log(f"[pusher] TIMEOUT {timeout}s sem terminal 7/7 em {sha[:7]}")
            return 1, detalhe
        dorme(poll)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repo-dir", default=".")
    ap.add_argument("--repo-slug", default="Deivisan/rodin-arch-kernel-7.3")
    ap.add_argument("--sha", default=None, help="SHA40 (padrao: HEAD do repo-dir)")
    ap.add_argument("--lock", default="/tmp/rodin73-pusher.lock")
    ap.add_argument("--timeout", type=float, default=3600)
    ap.add_argument("--poll", type=float, default=30)
    ap.add_argument("--sem-push", action="store_true")
    ap.add_argument("--gh", default="gh")
    ap.add_argument("--runs-json", default=None,
                    help="fixture: le runs de arquivo JSON (sem rede)")
    a = ap.parse_args(argv)

    lock_f = open(a.lock, "a+")
    try:
        fcntl.flock(lock_f, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        print(f"[pusher] lock ocupado ({a.lock}): outro pusher ativo; "
              "nao pusho, lote espera o proximo ciclo", file=sys.stderr)
        return 75
    # lock segurado ate o fim do processo (fd aberto) = push+espera
    # atomicos p/ o swarm: ninguem pusha no meio e cancela a rajada.
    sha = a.sha
    if sha is None:
        p = subprocess.run(["git", "-C", a.repo_dir, "rev-parse", "HEAD"],
                           capture_output=True, text=True)
        if p.returncode != 0:
            print(f"[pusher] rev-parse falhou: {p.stderr.strip()[:300]}",
                  file=sys.stderr)
            return 2
        sha = p.stdout.strip()
    if len(sha) != 40 or any(c not in "0123456789abcdef" for c in sha):
        print(f"[pusher] SHA invalido: {sha!r} (exige SHA40 minusculo)",
              file=sys.stderr)
        return 2
    if not a.sem_push:
        p = subprocess.run(
            ["git", "-C", a.repo_dir, "push", "origin", f"{sha}:refs/heads/main"],
            capture_output=True, text=True)
        sys.stderr.write(p.stderr)
        if p.returncode != 0:
            print("[pusher] push recusado (sem --force, por desenho)",
                  file=sys.stderr)
            return 1
    if a.runs_json:
        busca = lambda: json.loads(Path(a.runs_json).read_text())  # noqa: E731
    else:
        busca = lambda: consulta_gh(a.gh, a.repo_slug, sha)  # noqa: E731
    try:
        rc, _ = espera_7de7(sha, a.timeout, a.poll, busca)
    except (RuntimeError, json.JSONDecodeError) as e:
        print(f"[pusher] consulta falhou: {e}", file=sys.stderr)
        return 2
    print(f"[pusher] {'7/7 success' if rc == 0 else 'NAO fechou 7/7'} em {sha[:7]}")
    return rc


if __name__ == "__main__":
    sys.exit(main())
