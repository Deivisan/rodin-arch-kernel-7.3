#!/usr/bin/env python3
"""Permissoes/supply-chain dos workflows 7.3 (NAO-FLASHABLE, HW=0).

Censo b280ba1: os 8 workflows ja sao exemplares (permissions
contents:read, uses@SHA40, timeout+concurrency, sem
pull_request_target -- caca2-05/caca3-07 ja enforcam isso), mas as
invariantes abaixo NAO eram enforcadas e regrediam verdes:
  - secrets so no kernel-modal (dispatch-only): adicionar
    secrets.* a um workflow de pull_request, ou pull_request ao
    kernel-modal (isento do loop de trigger do caca3-07), passava.
  - zero cache de Actions: actions/cache@SHA40 com key fixa
    (envenenamento cross-branch) passava no pin SHA. Reintroduzir
    cache exige key com hashFiles + revisao: aqui e proibido.
  - persist-credentials: false em 12/12 checkouts: remover
    persistia o token no .git/config p/ os passos seguintes.
  - uses local (./.github/actions/...) ou docker:// nao tem '@':
    escapava do grep de pin SHA40 do caca2-05.
  - permissions flow-style {id-token: write} ou chave citada
    escapava dos greps de write (so bloco 'chave: write' e
    'contents: write' eram pegos); read-all idem.
  - lane9-seguranca: so *.yml era varrido; o GitHub tambem
    executa *.yaml em .github/workflows/ -- um evil.yaml hosted
    com pull_request + write-all + secrets.* + uses@main ao lado
    dos 9 .yml reais passava em silencio (medido ff917a2:
    sozinho so dava 'zero workflow'). Agora yml+yaml, e
    check-workflow-estrutura.py reprova arquivo fora da lista
    exata esperada (defesa em profundidade).

Uso: python3 scripts/ci/check-workflow-permissoes.py [dir-workflows]
"""
import pathlib
import re
import sys

# unico workflow com secrets: dispatch manual, nunca PR/push
COM_SECRETS = "kernel-modal.yml"
# self-hosted (modal efemero, d8 persistente): dispatch manual so,
# trigger de PR/push poria codigo de fork no runner
DISPATCH_ONLY = {"kernel-modal.yml", "kernel-d8.yml"}
TRIGGER_PRIVILEGIADO = re.compile(
    r"^\s+[\"']?(pull_request|pull_request_target|workflow_run|"
    r"repository_dispatch|issue_comment|schedule)[\"']?\s*:", re.M)
USES_OK = re.compile(
    r"uses:\s*[A-Za-z0-9_.-]+/[A-Za-z0-9_./-]+@[0-9a-f]{40}(\s|$)")
PROIBIDO = [
    (re.compile(r"actions/cache\b"), "actions/cache (key fixa envenena)"),
    (re.compile(r"^\s+cache(-dependency-path)?\s*:", re.M),
     "input cache: de setup-*"),
    (re.compile(r"\b(read-all|write-all)\b"), "permissions *-all"),
    (re.compile(r"permissions\s*:\s*\{"), "permissions flow-style"),
    (re.compile(r"[\"'][A-Za-z-]+[\"']\s*:\s*write\b"),
     "permissao write com chave citada"),
    (re.compile(r":\s*write(\s|,|\}|$)"), "permissao *: write"),
    (re.compile(r"persist-credentials\s*:\s*true"),
     "persist-credentials: true"),
    (re.compile(r"secrets\s*:\s*inherit"), "secrets: inherit"),
    (re.compile(r"github\.token\b"), "github.token explicito"),
]


def arquivos_workflow(diretorio):
    """*.yml E *.yaml: as duas extensoes executam no GitHub."""
    base = pathlib.Path(diretorio)
    return sorted(base.glob("*.yml")) + sorted(base.glob("*.yaml"))


def confere_textos(textos):
    """{nome: texto} -> erros. Puro, p/ mutante sem filesystem."""
    erros = []
    if not textos:
        return ["zero workflow (nunca PASS vazio)"]
    for nome in sorted(textos):
        # linha de comentario nao executa (e o ci-guardas documenta
        # os padroes proibidos em comentario): fora da analise
        texto = "\n".join(
            ln for ln in textos[nome].splitlines()
            if not ln.lstrip().startswith("#"))
        for padrao, motivo in PROIBIDO:
            if padrao.search(texto):
                erros.append(f"{nome}: proibido ({motivo})")
        # todo uses: tem que ser owner/repo@SHA40 (local/docker fora)
        for ln in texto.splitlines():
            if re.search(r"(^|\s-?\s)uses\s*:", ln) and not USES_OK.search(ln):
                erros.append(f"{nome}: uses sem pin SHA40: {ln.strip()}")
        # checkout nunca persiste credencial
        n_checkout = len(re.findall(r"actions/checkout@", texto))
        n_persist = len(re.findall(r"persist-credentials\s*:\s*false", texto))
        if n_checkout != n_persist:
            erros.append(f"{nome}: checkouts={n_checkout} "
                         f"persist-credentials:false={n_persist}")
        # secrets so no dispatch-only; dispatch-only sem trigger de PR
        if "secrets." in texto and nome != COM_SECRETS:
            erros.append(f"{nome}: secrets.* fora do {COM_SECRETS}")
        if nome in DISPATCH_ONLY:
            if TRIGGER_PRIVILEGIADO.search(texto) or re.search(
                    r"^\s+push\s*:", texto, re.M):
                erros.append(f"{nome}: trigger alem de workflow_dispatch "
                             "em workflow self-hosted/dispatch-only")
            if not re.search(r"^\s+workflow_dispatch\s*:", texto, re.M):
                erros.append(f"{nome}: sem workflow_dispatch")
    return erros


def confere(diretorio):
    arquivos = arquivos_workflow(diretorio)
    if not arquivos:
        return [f"zero workflow em {diretorio} (nunca PASS vazio)"]
    return confere_textos(
        {arq.name: arq.read_text() for arq in arquivos})


def main():
    diretorio = sys.argv[1] if len(sys.argv) > 1 else ".github/workflows"
    erros = confere(diretorio)
    if erros:
        for e in erros:
            print(f"FAIL workflow-permissoes: {e}", file=sys.stderr)
        return 1
    n = len(arquivos_workflow(diretorio))
    print(f"workflow-permissoes OK: {n} workflows conferidos")
    return 0


if __name__ == "__main__":
    sys.exit(main())
