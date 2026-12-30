#!/usr/bin/env python3
"""Gate estrutural de higiene dos workflows (.github/workflows/*.yml).

Adjacente ao gate inline do ci-guardas (caca2-05/caca3b-10), que ja
exige presenca de permissions/concurrency/timeout e pin SHA40 por
grep. Este checker fecha o que grep de presenca nao ve:
  - permissions EXATAMENTE {contents: read}: escopo extra mesmo
    read-only, ou permissions em nivel de job (override), reprova;
  - timeout-minutes com valor: job 1..60 (360 = default mascarado
    reprova), step nao pode exceder o timeout do job;
  - uses: so owner/repo[/path]@SHA40 (docker:// e action local
    sem @ escapavam do ban) e o MESMO SHA p/ a mesma action em
    todos os workflows (drift de pin entre workflows reprova);
  - checkout sempre com persist-credentials: false (token nao
    fica em .git/config p/ steps seguintes);
  - continue-on-error como chave YAML (qualquer forma, inclusive
    apos '- run: |') reprova; texto dentro de bloco run: e shell,
    nao chave;
  - if: false (ou ${{ false }}) em job/step reprova: job pulado
    deixa o workflow verde sem rodar o gate, mascara igual ao
    continue-on-error;
  - ${{ secrets. }} so no kernel-modal (dispatch-only); gate
    push/PR nao referencia segredo;
  - chave top-level duplicada (segundo bloco permissions/
    concurrency sobrescreve o primeiro em silencio) reprova;
  - conjunto exato de 9 workflows, nenhum .yaml fora do gate.
Stdlib apenas (runner sem PyYAML garantido). Sem rede, sem escrita.
Uso: check-rodin-ci-workflows.py [dir-workflows]
     check-rodin-ci-workflows.py --stdin-bundle  (teste: @@@ nome)
"""
import re
import sys
from pathlib import Path

ESPERADO = {
    "ci-apply-check.yml", "ci-build.yml", "ci-dtbs.yml",
    "ci-guardas.yml", "ci-testes-a.yml", "ci-testes-b.yml",
    "kernel-d8.yml", "kernel-modal.yml", "qemu-smoke.yml",
}
USES_OK = re.compile(r"^[\w.-]+/[\w.-]+(?:/[^\s@]+)?@([0-9a-f]{40})$")
CHAVE = re.compile(r"^(\s*)(?:-\s+)?[\"']?([\w-]+)[\"']?\s*:(?:\s+(.*))?$")
ESCOPOS = {
    "actions", "attestations", "checks", "contents", "deployments",
    "discussions", "id-token", "issues", "models", "packages",
    "pages", "pull-requests", "repository-projects",
    "security-events", "statuses",
}


def linhas_estruturais(texto):
    """(n, linha) fora de bloco run: | (shell nao e chave YAML)."""
    run_indent = None
    for n, linha in enumerate(texto.splitlines(), 1):
        if run_indent is not None:
            if linha.strip() and len(linha) - len(linha.lstrip()) <= run_indent:
                run_indent = None
            else:
                continue
        m = re.match(r"^(\s*)(-\s+)?run\s*:\s*[|>]", linha)
        if m:
            # '- run: |': a chave comeca apos o '- ', nao no traco.
            # Sem somar o prefixo, a chave seguinte do step (indent
            # da chave, ex. continue-on-error) era lida como shell
            # do bloco e escapava de todas as checagens.
            run_indent = len(m.group(1)) + len(m.group(2) or "")
        yield n, linha


def checa(nome, texto, pins, erros):
    def fail(msg):
        erros.append(f"{nome}: {msg}")

    if nome != "kernel-modal.yml" and re.search(
            r"\$\{\{\s*secrets\s*(?:\.|\[)", texto):
        fail("referencia a secrets fora do kernel-modal (dispatch-only)")
    top, jobs, job = {}, [], None
    perm_bloco, conc = None, {}
    linhas = list(linhas_estruturais(texto))
    for idx, (n, linha) in enumerate(linhas):
        if not linha.strip() or linha.lstrip().startswith("#"):
            continue
        m = CHAVE.match(linha)
        if not m:
            continue
        indent, chave, valor = len(m.group(1)), m.group(2), (m.group(3) or "").strip()
        if indent == 0:
            if chave in top:
                fail(f"linha {n}: chave top-level duplicada {chave!r}")
            top[chave] = n
            job = None
            if chave == "permissions":
                perm_bloco = []
            continue
        if indent == 2 and top.get("jobs") and list(top)[-1] == "jobs":
            job = {"nome": chave, "timeout": None, "runs-on": False, "chaves": set()}
            jobs.append(job)
            continue
        if chave == "permissions" and indent >= 4:
            fail(f"linha {n}: permissions em nivel de job/step (override)")
        if chave in ESCOPOS and re.match(r"^(read|write|none)\b", valor):
            if perm_bloco is not None and indent == 2:
                perm_bloco.append((chave, valor))
            else:
                fail(f"linha {n}: escopo {chave}: {valor} fora do bloco top-level")
        if indent == 2 and list(top)[-1:] == ["concurrency"]:
            conc[chave] = valor
        if job is not None and indent == 4:
            if chave in job["chaves"]:
                fail(f"linha {n}: chave duplicada no job {job['nome']}: {chave}")
            job["chaves"].add(chave)
            if chave == "runs-on":
                job["runs-on"] = True
            if chave == "timeout-minutes":
                if not valor.split("#")[0].strip().isdigit():
                    fail(f"linha {n}: timeout-minutes de job nao-inteiro: {valor!r}")
                else:
                    job["timeout"] = int(valor.split("#")[0])
                    if not 1 <= job["timeout"] <= 60:
                        fail(f"linha {n}: timeout de job {job['timeout']} fora de 1..60")
        if chave == "timeout-minutes" and indent >= 8 and job and job["timeout"]:
            v = valor.split("#")[0].strip()
            if v.isdigit() and int(v) > job["timeout"]:
                fail(f"linha {n}: timeout de step {v} > job {job['timeout']}")
        if chave == "continue-on-error":
            fail(f"linha {n}: continue-on-error mascara gate fail-closed")
        if chave == "if" and re.match(
                r"^(?:\$\{\{\s*)?false\s*(?:\}\})?\s*(?:#.*)?$",
                valor, re.IGNORECASE):
            fail(f"linha {n}: if: false pula job/step (gate mascarado)")
        if chave == "uses":
            alvo = valor.split("#")[0].strip().strip("\"'")
            mm = USES_OK.match(alvo)
            if not mm:
                fail(f"linha {n}: uses sem pin owner/repo@SHA40: {alvo!r}")
            else:
                action = alvo.split("@")[0]
                if pins.setdefault(action, mm.group(1)) != mm.group(1):
                    fail(f"linha {n}: pin divergente p/ {action}")
                if action == "actions/checkout":
                    prox = [l for _, l in linhas[idx + 1:idx + 5]]
                    if not any(re.match(r"^\s+persist-credentials\s*:\s*false\s*$", l)
                               for l in prox):
                        fail(f"linha {n}: checkout sem persist-credentials: false")
    if perm_bloco != [("contents", "read")]:
        fail(f"permissions != exatamente contents: read ({perm_bloco})")
    base = nome[:-4]
    if conc.get("group") != base + "-${{ github.ref }}":
        fail(f"concurrency.group fora de {base}-ref: {conc.get('group')!r}")
    esperado_cancel = "false" if nome in ("kernel-modal.yml", "kernel-d8.yml") else \
        "${{ github.ref != 'refs/heads/main' }}"
    if conc.get("cancel-in-progress") != esperado_cancel:
        fail(f"cancel-in-progress != {esperado_cancel!r}")
    if not jobs:
        fail("nenhum job encontrado")
    for j in jobs:
        if not j["runs-on"] or j["timeout"] is None:
            fail(f"job {j['nome']}: runs-on={j['runs-on']} timeout={j['timeout']}")


def main(argv):
    erros, pins, arquivos = [], {}, {}
    if argv[1:] == ["--stdin-bundle"]:
        nome = None
        for linha in sys.stdin.read().splitlines():
            if linha.startswith("@@@ "):
                nome = linha[4:].strip()
                arquivos[nome] = []
            elif nome:
                arquivos[nome].append(linha)
        arquivos = {k: "\n".join(v) for k, v in arquivos.items()}
    else:
        d = Path(argv[1]) if len(argv) > 1 else Path(".github/workflows")
        if not d.is_dir():
            print(f"FAIL: dir de workflows ausente: {d}", file=sys.stderr)
            return 1
        for p in sorted(d.iterdir()):
            if p.suffix == ".yaml":
                erros.append(f"{p.name}: .yaml fora do gate *.yml")
            elif p.suffix == ".yml":
                arquivos[p.name] = p.read_text(encoding="utf-8")
    if set(arquivos) != ESPERADO:
        erros.append(f"conjunto de workflows {sorted(arquivos)} != esperado "
                     f"{sorted(ESPERADO)} (novo/removido exige atualizar o gate)")
    for nome in sorted(arquivos):
        checa(nome, arquivos[nome], pins, erros)
    if erros:
        for e in erros:
            print(f"FAIL: {e}", file=sys.stderr)
        return 1
    print(f"OK: {len(arquivos)} workflows, pins consistentes "
          f"({len(pins)} actions), permissions minimas, timeouts com valor")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
