#!/usr/bin/env python3
"""Fail-fast/dedup: job pesado so roda se a guarda leve passar.

Problema (metodologia2, 29/12): 1 causa barata (pin/estrutura/
orfao/permissao quebrados) amplificava p/ ~6 runs pesados
vermelhos apos 30-40min cada (build, qemu, dtbs, testes...),
escondendo a causa e queimando fila/D8. Correcao travada aqui:
ci-build, qemu-smoke e kernel-d8 tem job `guarda` leve (hosted
ubuntu-24.04, timeout <= 5, subconjunto identico dos checkers
stdlib do ci-guardas, sem apt/sudo/secrets) e o job pesado
declara `needs: guarda` -- guarda vermelha = pesado skipped,
1 vermelho nomeado em minutos, nao 6 apos meia hora.

Forma inline de proposito, nao reutilizavel: job `uses:`/
workflow_call e reprovado por check-self-hosted-fork.py, e
workflow_run executaria no contexto da branch padrao (perigoso
com fork + runner persistente). A guarda e hosted SEMPRE,
inclusive no kernel-d8: ela nunca ocupa nem alcanca a D8, e o
kernel-d8 segue somente workflow_dispatch (fork nao dispara;
a guarda so evita ocupar a D8 por 38min com causa barata).
O ci-guardas monolito segue rodando e creditando como antes;
isto nao substitui nem enfraquece guarda alguma.

Reprova (rc=1, fail-closed) se: guarda ausente/pesada/self-
hosted/com mascara/com secrets/com sudo-apt/checkout sem pin
ou com credencial persistida; checker da lista nao executado
na guarda; pesado sem needs da guarda ou com desvio de gate
(always/!cancelled/continue-on-error); kernel-d8 com trigger
alem de workflow_dispatch; permissoes alem de contents:read.
Stdlib apenas, sem rede, sem escrita. NAO-FLASHABLE, HW=0.
Uso: check-failfast-guarda.py [raiz-do-repo]
"""
import re
import sys
from pathlib import Path

# workflow -> jobs pesados que exigem a guarda
PESADOS = {
    "ci-build.yml": ["kernel-mini"],
    "qemu-smoke.yml": ["qemu"],
    "kernel-d8.yml": ["build"],
}
# Subconjunto barato e identico ao ci-guardas (stdlib, sem apt):
# higiene/pin, patches, estrutura/permissoes de workflow, trava
# self-hosted x fork, artefato trackeado, orfaos e esta trava.
CHECKERS_GUARDA = [
    "scripts/ci/check-higiene-repo.py",
    "scripts/ci/check-patches-sanitizados.py",
    "scripts/check-rodin-ci-workflows.py",
    "scripts/ci/check-workflow-permissoes.py",
    "scripts/ci/check-workflow-estrutura.py",
    "scripts/ci/check-self-hosted-fork.py",
    "scripts/ci/check-artefatos-trackeados.py",
    "scripts/ci/check-ci-orfaos.py",
    "scripts/ci/check-failfast-guarda.py",
]
CHECKOUT_PIN = "actions/checkout@11d5960a326750d5838078e36cf38b85af677262"


def jobs_de(texto):
    """{job: [linhas do bloco]} por indentacao (2 espacos)."""
    jobs, atual, em_jobs = {}, None, False
    for linha in texto.splitlines():
        if re.match(r"^jobs:\s*$", linha):
            em_jobs = True
            continue
        if em_jobs and re.match(r"^\S", linha):
            em_jobs = False
        if not em_jobs:
            continue
        m = re.match(r"^  ([\w-]+):\s*$", linha)
        if m:
            atual = m.group(1)
            jobs[atual] = []
        elif atual is not None:
            jobs[atual].append(linha)
    return jobs


def needs_de(linhas):
    """needs escalar, flow ou lista em bloco -> lista de nomes."""
    needs = []
    for i, linha in enumerate(linhas):
        m = re.match(r"^    needs:\s*(.*)$", linha)
        if not m:
            continue
        resto = m.group(1).split("#")[0].strip()
        if resto:
            needs += re.findall(r"[\w-]+", resto.strip("[]"))
        else:
            for prox in linhas[i + 1:]:
                mm = re.match(r"^      - ([\w-]+)\s*(#.*)?$", prox)
                if not mm:
                    break
                needs.append(mm.group(1))
    return needs


def triggers_de(texto):
    """Triggers do top-level `on:` em bloco (forma deste repo)."""
    trig, em_on = [], False
    for linha in texto.splitlines():
        if re.match(r"^on:\s*$", linha):
            em_on = True
            continue
        if em_on:
            m = re.match(r"^  ([a-z_]+):", linha)
            if m:
                trig.append(m.group(1))
            elif re.match(r"^\S", linha):
                break
    return trig


def checa(nome, texto, erros):
    # permissoes: so contents:read, nunca write
    if not re.search(r"^permissions:\n  contents: read\s*$", texto, re.M):
        erros.append(f"{nome}: permissions != contents:read exato")
    if re.search(r"contents:\s*write|secrets:\s*inherit", texto):
        erros.append(f"{nome}: contents:write ou secrets:inherit")
    if "pull_request_target" in triggers_de(texto):
        erros.append(f"{nome}: pull_request_target proibido")
    if nome == "kernel-d8.yml" and triggers_de(texto) != ["workflow_dispatch"]:
        erros.append(
            f"{nome}: triggers {triggers_de(texto)} != [workflow_dispatch] "
            "(fork alcancaria a D8 self-hosted)")
    jobs = jobs_de(texto)
    if "guarda" not in jobs:
        erros.append(f"{nome}: job 'guarda' ausente (pesado sem fail-fast)")
        return
    bloco = "\n".join(jobs["guarda"])
    if not re.search(r"^    runs-on: ubuntu-24\.04\s*(#.*)?$", bloco, re.M):
        erros.append(f"{nome}: guarda sem runs-on ubuntu-24.04 hosted exato "
                     "(guarda nunca self-hosted/D8)")
    m = re.search(r"^    timeout-minutes: (\d+)", bloco, re.M)
    if not m or int(m.group(1)) > 5:
        erros.append(f"{nome}: guarda timeout ausente ou > 5 (nao e leve)")
    if CHECKOUT_PIN not in bloco:
        erros.append(f"{nome}: guarda sem checkout pinado por SHA")
    if not re.search(r"^          persist-credentials: false\s*$",
                     bloco, re.M):
        erros.append(f"{nome}: guarda sem persist-credentials: false")
    for checker in CHECKERS_GUARDA:
        if not re.search(rf"^          python3 {re.escape(checker)}\s*$",
                         bloco, re.M):
            erros.append(f"{nome}: guarda nao executa {checker}")
    if re.search(r"continue-on-error|if:\s*always|secrets\.|sudo |apt-get",
                 bloco):
        erros.append(f"{nome}: guarda com mascara/secrets/sudo/apt")
    if re.search(r"^    uses:", bloco, re.M):
        erros.append(f"{nome}: guarda reutilizavel (uses:) proibida")
    for pesado in PESADOS[nome]:
        if pesado not in jobs:
            erros.append(f"{nome}: job pesado {pesado} ausente")
            continue
        linhas = jobs[pesado]
        if "guarda" not in needs_de(linhas):
            erros.append(f"{nome}: {pesado} sem needs da guarda "
                         "(pesado roda mesmo com causa barata quebrada)")
        corpo = "\n".join(linhas)
        if re.search(r"^    if:.*(always|!cancelled)", corpo, re.M):
            erros.append(f"{nome}: {pesado} com if que fura o gate da guarda")
        if re.search(r"^    continue-on-error:", corpo, re.M):
            erros.append(f"{nome}: {pesado} com continue-on-error (mascara)")


def main(argv):
    raiz = Path(argv[1]) if len(argv) > 1 else Path.cwd()
    erros = []
    for nome in sorted(PESADOS):
        p = raiz / ".github" / "workflows" / nome
        if not p.is_file():
            erros.append(f"{nome}: arquivo ausente em {p}")
            continue
        checa(nome, p.read_text(encoding="utf-8"), erros)
    if erros:
        for e in erros:
            print(f"FAIL: {e}", file=sys.stderr)
        return 1
    print("OK: build/qemu/D8 pesados dependem da guarda leve hosted "
          "(needs), sem mascara, D8 dispatch-only")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
