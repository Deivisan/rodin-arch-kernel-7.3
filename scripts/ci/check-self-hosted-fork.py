#!/usr/bin/env python3
"""Trava self-hosted x fork PR (repo PUBLICO). Fail-closed, sem deps.

Parser endurecido (label sem o literal "self-hosted" ja seleciona
runner, caixa/quotes, lista multilinha, dict {group:}, expressao
${{ matrix/inputs }}, job com underscore/maiuscula, trigger
inline/quoted, secrets herdado do top-level) + allowlist de
TUPLAS EXATAS (arquivo, job, runs-on, triggers). So duas tuplas
existem, ambas dispatch-only (estado @5317155):
  kernel-modal/build  efemero Modal, so workflow_dispatch;
  kernel-d8/build     persistente D8, so workflow_dispatch.
ci-build/qemu/dtbs/leves seguem hosted ubuntu-24.04 com
pull_request: migrar ci-build p/ D8 (push+dispatch sem PR) exige
trocar a tupla aqui no mesmo commit e provar run dispatch verde
antes -- sem isso, ci-build self-hosted reprova nesta trava.
Qualquer outro job self-hosted, label trocado, trigger a mais ou
secrets alcancavel reprova. Forma nao reconhecida reprova, nao passa.

Isto e defesa em profundidade na main: PR de fork edita o proprio
workflow e executa antes de qualquer guarda reprovar (guardas rodam
em paralelo, nao sao gate de execucao). A trava real e settings
(fork-pr-contributor-approval=all_external_contributors) + nunca
aprovar PR externo sem ler diff de .github/workflows/**.
Ver docs/self-hosted-fork-seguranca.md.
"""
import re
import sys
from pathlib import Path

TUPLAS = {
    ("kernel-modal.yml", "build"): (
        ["self-hosted", "modal", "x64", "kernel64"],
        ["workflow_dispatch"],
    ),
    ("kernel-d8.yml", "build"): (
        ["self-hosted", "linux", "arm64", "d8", "kernel"],
        ["workflow_dispatch"],
    ),
}
# Qualquer um destes labels ja seleciona runner self-hosted deste
# repo (efemero Modal ou persistente D8), mesmo sem "self-hosted".
LABELS_SELF_HOSTED = {
    "self-hosted", "modal", "x64", "kernel64",
    "d8", "kernel", "arm64", "linux", "deivibuild",
}


def _limpar(token):
    return token.strip().strip("[]{}'\"").strip().lower()


def triggers(texto):
    """Triggers do top-level `on:`: bloco, inline, lista ou quoted."""
    linhas = texto.splitlines()
    for i, linha in enumerate(linhas):
        m = re.match(r"""^["']?on["']?:\s*(.*?)\s*$""", linha)
        if not m:
            continue
        resto = m.group(1).split("#")[0].strip()
        if resto:  # on: pull_request | on: [a, b] | on: {a: null}
            return [t for t in (_limpar(x.split(":")[0])
                                for x in resto.split(","))
                    if re.fullmatch(r"[a-z_]+", t)]
        achados = []
        for seguinte in linhas[i + 1:]:
            m2 = re.match(r"""^  ["']?([a-z_]+)["']?\s*:""", seguinte)
            if m2:
                achados.append(m2.group(1))
            elif re.match(r"^\S", seguinte):
                break
        return achados
    return []


def jobs(texto):
    """(nome, bloco) de cada job sob `jobs:` (indentacao 2)."""
    linhas, dentro, atual, bloco = texto.splitlines(), False, None, []
    for linha in linhas:
        if re.match(r"^jobs:\s*$", linha):
            dentro = True
            continue
        if dentro:
            m = re.match(r"""^  ["']?([A-Za-z0-9_-]+)["']?:\s*$""", linha)
            if m:
                if atual:
                    yield atual, "\n".join(bloco)
                atual, bloco = m.group(1), []
            elif atual is not None:
                bloco.append(linha)
    if atual:
        yield atual, "\n".join(bloco)


def labels_runs_on(bloco):
    """Labels normalizados do runs-on, ou None se forma dinamica.

    Cobre inline, lista multilinha e dict {group:, labels:}.
    Expressao ${{ }} e dinamica: devolve None (fail-closed).
    """
    linhas = bloco.splitlines()
    for i, linha in enumerate(linhas):
        m = re.match(r"^(\s+)runs-on:\s*(.*?)\s*$", linha)
        if not m:
            continue
        indent, valor = len(m.group(1)), m.group(2).split("#")[0].strip()
        if "${{" in valor or valor.startswith("{"):
            return None  # expressao ou dict {group:}: nao auditavel
        if valor:
            return [_limpar(x) for x in
                    re.split(r"[,\s]+", valor.strip("[]{}"))
                    if _limpar(x) and _limpar(x) not in ("group", "labels")]
        labels = []
        for seguinte in linhas[i + 1:]:
            item = re.match(r"^(\s+)-\s*(.+?)\s*$", seguinte)
            if item and len(item.group(1)) > indent:
                labels.append(_limpar(item.group(2).split("#")[0]))
            elif seguinte.strip():
                break
        return labels
    return []


def checar(raiz):
    erros = []
    wf_dir = Path(raiz) / ".github" / "workflows"
    arquivos = sorted(wf_dir.glob("*.yml")) + sorted(wf_dir.glob("*.yaml"))
    if not arquivos:
        return [f"nenhum workflow em {wf_dir} (guarda nao executou)"]
    for arq in arquivos:
        texto = arq.read_text(encoding="utf-8", errors="strict")
        trig = triggers(texto)
        if "pull_request_target" in trig:
            erros.append(f"{arq.name}: pull_request_target proibido")
        if re.search(r"^\s+secrets:\s*inherit\s*$", texto, re.M):
            erros.append(f"{arq.name}: secrets: inherit proibido")
        cabecalho = texto.split("\njobs:", 1)[0]
        for nome, bloco in jobs(texto):
            if re.search(r"^    uses:\s*\S", bloco, re.M):
                erros.append(
                    f"{arq.name}:{nome}: job reutilizavel (uses:) "
                    "proibido; runs-on mora no chamado, fora da trava")
                continue
            labels = labels_runs_on(bloco)
            if labels is None:
                erros.append(
                    f"{arq.name}:{nome}: runs-on dinamico (expressao) "
                    "proibido; label tem que ser literal auditavel")
                continue
            if not labels:
                erros.append(f"{arq.name}:{nome}: sem runs-on")
                continue
            if not LABELS_SELF_HOSTED & set(labels):
                continue
            esperado = TUPLAS.get((arq.name, nome))
            if esperado is None:
                erros.append(
                    f"{arq.name}:{nome}: self-hosted fora das tuplas "
                    f"exatas {sorted(TUPLAS)}: {labels} triggers={trig}")
                continue
            labels_ok, trig_ok = esperado
            if labels != labels_ok or trig != trig_ok:
                erros.append(
                    f"{arq.name}:{nome}: self-hosted diverge da tupla "
                    f"exata runs-on={labels_ok} triggers={trig_ok}: "
                    f"{labels} triggers={trig} (pull_request em "
                    "self-hosted = fork na maquina)")
            if "secrets." in bloco or "secrets." in cabecalho:
                erros.append(
                    f"{arq.name}:{nome}: secrets alcancavel por job "
                    "self-hosted (job ou env top-level herdado)")
    return erros


def main():
    raiz = sys.argv[1] if len(sys.argv) > 1 else "."
    erros = checar(raiz)
    for e in erros:
        print(f"FAIL: {e}", file=sys.stderr)
    if erros:
        return 1
    print("OK: self-hosted so nas tuplas exatas "
          "(kernel-modal/kernel-d8 dispatch-only)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
