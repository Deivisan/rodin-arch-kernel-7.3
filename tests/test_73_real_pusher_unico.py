#!/usr/bin/env python3
"""Testes do pusher unico (flock + terminal 7/7 mesmo SHA).

Offline, sem rede/push/escrita: avalia/espera_7de7 em memoria
(transicao in_progress->success prova o poll) e lock segurado
neste processo (2o pusher via subprocess sai 75 sem esperar).
HW=0, NAO-FLASHABLE.
"""
import fcntl
import importlib.util
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PUSHER = ROOT / "scripts/ci/pusher-unico.py"
spec = importlib.util.spec_from_file_location("pusher_unico", PUSHER)
pusher = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pusher)
SHA = "a" * 40
OUTRO = "b" * 40


def runs(status="completed", conclusion="success", sha=SHA, base=100):
    return [{"workflowName": w, "headSha": sha, "status": status,
             "conclusion": conclusion, "databaseId": base + i}
            for i, w in enumerate(pusher.WORKFLOWS_7)]


class PusherUnico(unittest.TestCase):
    def test_7de7_success_mesmo_sha(self):
        estado, _ = pusher.avalia(runs(), SHA)
        self.assertEqual(estado, "ok")

    def test_sha_errado_nao_credita(self):
        estado, detalhe = pusher.avalia(runs(sha=OUTRO), SHA)
        self.assertEqual(estado, "espera")
        self.assertTrue(all(v == "ausente" for v in detalhe.values()))

    def test_dispatch_only_nao_conta_no_7de7(self):
        r = runs()[:-1] + [{"workflowName": "kernel-d8", "headSha": SHA,
                            "status": "completed", "conclusion": "success",
                            "databaseId": 999}]
        estado, detalhe = pusher.avalia(r, SHA)
        self.assertEqual(estado, "espera")
        self.assertEqual(detalhe["qemu-smoke"], "ausente")

    def test_cancelado_rajada_falha_imediato(self):
        r = runs()
        r[1].update(conclusion="cancelled")  # ci-build cancelado
        estado, detalhe = pusher.avalia(r, SHA)
        self.assertEqual(estado, "fail")
        self.assertEqual(detalhe["ci-build"], "cancelled")

    def test_rerun_mais_novo_substitui_cancelado(self):
        r = runs()
        r.append({"workflowName": "ci-build", "headSha": SHA,
                  "status": "completed", "conclusion": "cancelled",
                  "databaseId": 50})  # velho: nao manda
        estado, _ = pusher.avalia(r, SHA)
        self.assertEqual(estado, "ok")
        r.append({"workflowName": "ci-build", "headSha": SHA,
                  "status": "in_progress", "conclusion": "",
                  "databaseId": 500})  # re-run novo: volta a esperar
        estado, detalhe = pusher.avalia(r, SHA)
        self.assertEqual(estado, "espera")
        self.assertEqual(detalhe["ci-build"], "in_progress")

    def test_espera_poll_ate_terminal(self):
        seq = iter([runs("in_progress", ""), runs("in_progress", ""),
                    runs()])
        rc, _ = pusher.espera_7de7(SHA, timeout=60, poll=0,
                                   busca=lambda: next(seq),
                                   dorme=lambda s: None,
                                   log=lambda m: None)
        self.assertEqual(rc, 0)

    def test_espera_timeout_sem_7de7(self):
        relogio = iter([0.0, 0.0, 10.0, 20.0])
        rc, detalhe = pusher.espera_7de7(
            SHA, timeout=5, poll=1, busca=lambda: runs()[:-1],
            dorme=lambda s: None, agora=lambda: next(relogio),
            log=lambda m: None)
        self.assertEqual(rc, 1)
        self.assertEqual(detalhe["qemu-smoke"], "ausente")

    def test_lock_ocupado_sai_75(self):
        # lock em /dev/null nao serve (flock precisa fd de arquivo);
        # usa o proprio script como arquivo de lock (so leitura).
        with open(PUSHER, "rb") as f:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            p = subprocess.run(
                [sys.executable, str(PUSHER), "--sem-push", "--sha", SHA,
                 "--lock", str(PUSHER)],
                capture_output=True, text=True, timeout=10)
        self.assertEqual(p.returncode, 75, p.stdout + p.stderr)
        self.assertIn("lock ocupado", p.stderr)


if __name__ == "__main__":
    unittest.main()
