#!/usr/bin/env python3
"""Guard anti-orfaos de lane (offline, HW=0, NAO-FLASHABLE).

Caca-1050 lane07 rebaseada: mini-build.yml extinto e mascara `|| true`
ja reprovada no ci-guardas; check-ci-orfaos cobre checker/teste nao
executado, mas NAO lane lab/swarm sem teste nem .py de topo de lane
nunca citado (gerador dessincroniza da fixture em silencio). Este
guard reprova: (1) lane sem nenhum tests/test_*.py citando-a;
(2) .py no topo de lane cujo stem nao e citado por teste da lane nem
por outro .py/.sh/.md da lane; (3) workflow mascarando
unittest/compileall com `|| true`. Baselines = medido na main do
rebase, ratchet exato: orfao novo reprova e baseline obsoleta
(orfao corrigido sem encolher a lista) tambem reprova. Este arquivo
se exclui do corpus (a baseline cita lane/stem e se auto-citaria).
ORFAOS_ROOT sobrescreve a raiz (mutante em staging).
"""
import os
import re
import unittest
from pathlib import Path

ROOT = Path(os.environ.get("ORFAOS_ROOT") or Path(__file__).resolve().parents[1])
SELF = "test_orfaos_guard.py"

BASELINE_SEM_TESTE = {
    'w13-73-placar-decomp',
}

BASELINE_ORFAOS = {
    'w1-73-rtc/gen_fixtures.py',
    'w12-73-nfc12/nfc12_gen_fixtures.py',
    'w12-73-timer12/timer12_gen.py',
    'w13-73-defconfig13/defconfig13_gen_fixtures.py',
    'w13-73-gates13/gates13_gen.py',
    'w13-73-kvm13/kvm13_gen.py',
    'w14-73-bpf14/bpf14_gen_fixtures.py',
    'w14-73-iouring14/iouring14_gen.py',
    'w14-73-modules14/modules14_gen_fixtures.py',
    'w14-73-netfilter14/netfilter14_gen.py',
    'w14-73-wireguard14/wireguard14_gen.py',
    'w16-73-dentry16/dentry16_gen.py',
    'w16-73-io16/io16_gen.py',
    'w16-73-pipe16/pipe16_gen.py',
    'w16-73-timer16/timer16_gen.py',
    'w16-73-vmalloc16/vmalloc16_gen.py',
    'w17-73-aio17/aio17_gen.py',
    'w17-73-directio17/directio17_gen.py',
    'w17-73-journal17/journal17_gen.py',
    'w17-73-lease17/lease17_gen.py',
    'w17-73-sync17/sync17_gen.py',
    'w5-73-touch5/touch5_modelo.py',
    'w7-73-suspend7/suspend7_gen.py',
}


def _tests_src():
    d = ROOT / "tests"
    return {p.name: p.read_text(errors="replace")
            for p in sorted(d.glob("test_*.py")) if p.name != SELF} \
        if d.is_dir() else {}


def _scan():
    lanes_dir = ROOT / "lab" / "swarm"
    tests = _tests_src()
    sem_teste, orfaos = [], []
    for lane in sorted(p for p in lanes_dir.iterdir() if p.is_dir()):
        tsrc = "".join(s for s in tests.values() if lane.name in s)
        if not tsrc:
            sem_teste.append(lane.name)
        outros = {p.name: p.read_text(errors="replace")
                  for p in lane.iterdir()
                  if p.is_file() and p.suffix in (".py", ".sh", ".md")}
        for py in sorted(lane.glob("*.py")):
            if py.stem == "__init__":
                continue
            corpus = tsrc + "".join(v for k, v in outros.items()
                                     if k != py.name)
            if not re.search(r"\b" + re.escape(py.stem) + r"\b", corpus):
                orfaos.append(f"{lane.name}/{py.name}")
    return sem_teste, orfaos


class OrfaosGuard(unittest.TestCase):
    def test_lane_sem_teste_e_py_orfao_ratchet(self):
        self.assertTrue((ROOT / "lab" / "swarm").is_dir(),
                        "sem lab/swarm: guard nao pode pular")
        sem_teste, orfaos = _scan()
        self.assertEqual(sorted(set(sem_teste) - BASELINE_SEM_TESTE), [],
                         "lanes sem teste novas")
        self.assertEqual(sorted(BASELINE_SEM_TESTE - set(sem_teste)), [],
                         "baseline sem-teste obsoleta: encolher")
        self.assertEqual(sorted(set(orfaos) - BASELINE_ORFAOS), [],
                         "py orfaos novos")
        self.assertEqual(sorted(BASELINE_ORFAOS - set(orfaos)), [],
                         "baseline orfaos obsoleta: encolher")

    def test_workflow_sem_mascara_or_true(self):
        wf = ROOT / ".github" / "workflows"
        self.assertTrue(wf.is_dir(), "sem workflows: guard nao pode pular")
        mascarados = []
        for p in sorted(wf.glob("*.yml")) + sorted(wf.glob("*.yaml")):
            for i, linha in enumerate(
                    p.read_text(errors="replace").splitlines(), 1):
                if ("unittest" in linha or "compileall" in linha) \
                        and "|| true" in linha:
                    mascarados.append(f"{p.name}:{i}: {linha.strip()}")
        self.assertEqual(mascarados, [], f"gate mascarado: {mascarados}")


if __name__ == "__main__":
    unittest.main()
