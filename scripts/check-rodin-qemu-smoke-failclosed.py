#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Checker fail-closed do workflow qemu-smoke (rodin 7.3, NAO-FLASHABLE, HW0).

Verde no qemu-smoke so vale se o workflow, textualmente:
  1. nao mascara falha: sem ``|| true``/``|| :``/``|| echo``/``|| exit 0``,
     sem ``continue-on-error: true`` e sem ``set +e``;
  2. nao mascara timeout: qemu roda sob ``timeout``, o codigo 124
     (timeout estourou) e tratado explicitamente como FAIL e a linha do
     timeout nao tem ``||`` salvando o resultado;
  3. exige o marcador RODIN_INITRAMFS_OK *assertado* no log do boot
     (``grep -q RODIN_INITRAMFS_OK <log>``) -- ``echo RODIN_INITRAMFS_OK``
     sozinho e marcador falso e reprova;
  4. exige Image presente e nao-vazia antes do boot
     (``test -s ...Image`` ou variavel apontando para ``.../Image``) e o
     ``-kernel`` do qemu referencia essa Image (nunca ``/dev/null``);
  5. nenhum job/step morto por condicao constante-falsa (``if: false``
     e variantes): job pulado nao boota nada e nao pode dar PASS.

Qualquer ausencia = FAIL (exit 1). Sem dependencias alem da stdlib, para
rodar no GitHub Actions gratuito. Nao boota nada, nao toca hardware.

Uso: check-rodin-qemu-smoke-failclosed.py [caminho-do-workflow]
     (padrao: .github/workflows/qemu-smoke.yml)
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

MARCADOR = "RODIN_INITRAMFS_OK"

# Mascara de falha em qualquer linha executavel do workflow.
_MASCARAS = [
    (re.compile(r"\|\|\s*true\b"), "|| true mascara falha"),
    (re.compile(r"\|\|\s*:(?:\s|$)"), "|| : mascara falha"),
    (re.compile(r"\|\|\s*echo\b"), "|| echo mascara falha"),
    (re.compile(r"\|\|\s*exit\s+0\b"), "|| exit 0 mascara falha"),
    (re.compile(r"continue-on-error:\s*true\b"), "continue-on-error: true mascara falha"),
    (re.compile(r"\bset\s+\+e\b"), "set +e desliga fail-closed"),
]


def _linhas_executaveis(texto: str) -> list[str]:
    """Linhas sem comentarios de linha inteira (comentario nao executa)."""
    return [ln for ln in texto.splitlines() if not ln.lstrip().startswith("#")]


_FALSOS = {"false", "0", "no", "off", "null", "~", "!true", "not true"}


def _condicao_morta(cond: str) -> bool:
    """True se a condicao ``if:`` e constante-falsa (job/step nunca roda).

    Normaliza ``${{ }}``, aspas e caixa; avalia expressoes so com
    constantes booleanas (``false || false``, ``!true``) e conjuncao
    com ``false`` (``false && x``, ``x && false``), que e morta
    qualquer que seja o outro lado. Condicao real (``always()``,
    ``github.ref == ...``) nao e morta.
    """
    c = cond.strip().strip("\"'").strip()
    if c.startswith("${{") and c.endswith("}}"):
        c = c[3:-2].strip().strip("\"'").strip()
    c = re.sub(r"\s+", " ", c.lower())
    if c in _FALSOS:
        return True
    if re.search(r"(^|&&|\|\|)\s*\(?\s*false\s*\)?\s*(&&|$)", c) and "||" not in c:
        return True
    if re.fullmatch(r"[()!&|a-z0-9 ]+", c) and set(re.findall(r"[a-z]+", c)) <= {
        "false", "true", "no", "off", "not",
    }:
        expr = c.replace("&&", " and ").replace("||", " or ").replace("!", " not ")
        for palavra, valor in [("false", "False"), ("true", "True"),
                               ("no", "False"), ("off", "False")]:
            expr = re.sub(rf"\b{palavra}\b", valor, expr)
        try:
            return eval(expr, {"__builtins__": {}}, {}) is False  # noqa: S307 - so constantes
        except Exception:
            return False
    return False


def validar(texto: str, script_texto: str | None = None) -> list[str]:
    """Retorna lista de erros; vazia = PASS. Fail-closed: duvida = erro."""
    erros: list[str] = []
    linhas = _linhas_executaveis(texto)
    corpo = "\n".join(linhas)

    # 1. Nenhuma mascara de falha.
    for padrao, msg in _MASCARAS:
        if padrao.search(corpo):
            erros.append(msg)

    # 1b. Nenhum job/step morto: if: constante-falso pula o boot (ou o
    # proprio checker) e o workflow fica verde sem provar nada.
    for ln in linhas:
        m = re.match(r"\s*-?\s*if:\s*(.+?)\s*$", ln)
        if m and _condicao_morta(m.group(1)):
            erros.append(f"job/step morto por if: constante-falso: {ln.strip()}")

    # 2. qemu sob timeout, sem || salvando, com 124 = FAIL explicito.
    linhas_qemu = [ln for ln in linhas if "qemu-system-aarch64" in ln]
    # Boot delegado: workflow chama scripts/qemu-smoke-rodin.sh --virt e
    # quem roda timeout/qemu/-kernel e o script; conferir o script real,
    # nunca aceitar a delegacao no escuro.
    delegado = "scripts/qemu-smoke-rodin.sh" in corpo and "--virt" in corpo
    if delegado and not linhas_qemu:
        if not script_texto:
            erros.append("boot delegado a qemu-smoke-rodin.sh sem script conferido: sem prova, sem PASS")
        else:
            for padrao, msg in [
                (r"QEMU_BIN:-qemu-system-aarch64", "script delegado sem qemu-system-aarch64 padrao"),
                (r"timeout --signal=TERM --kill-after=", "script delegado sem timeout com kill-after"),
                (r'-kernel "\$image"', "script delegado sem -kernel da Image"),
                (r"124=timeout", "script delegado sem tratar 124 como timeout/FAIL"),
                (r"RODIN_INITRAMFS_OK", "script delegado sem marcador RODIN_INITRAMFS_OK"),
                (r"Kernel panic", "script delegado sem reprovar Kernel panic"),
                (r"Run /init", "script delegado sem exigir Run /init"),
            ]:
                if not re.search(padrao, script_texto):
                    erros.append(msg)
    elif not linhas_qemu:
        erros.append("qemu-system-aarch64 ausente: sem boot, sem PASS")
    linhas_timeout_qemu = [
        ln for ln in linhas if re.search(r"\btimeout\b", ln) and "qemu-system-aarch64" in ln
    ]
    # timeout pode estar na linha anterior com continuacao de barra.
    if linhas_qemu and not linhas_timeout_qemu:
        junto = re.sub(r"\\\n\s*", " ", corpo)
        if not re.search(r"\btimeout\b[^\n]*qemu-system-aarch64", junto):
            erros.append("qemu sem timeout: boot pode travar ate o limite do job")
        elif "||" in re.search(r"[^\n]*\btimeout\b[^\n]*qemu-system-aarch64[^\n]*", junto).group(0):
            erros.append("timeout do qemu com || mascara o estouro")
    for ln in linhas_timeout_qemu:
        if "||" in ln:
            erros.append("timeout do qemu com || mascara o estouro")
            break
    if not delegado and not re.search(r"(-eq\s*124|==\s*124|=\s*124\b|124\))", corpo):
        erros.append("timeout mascarado: codigo 124 nao tratado como FAIL explicito")

    # 3. Marcador assertado no log, nao apenas ecoado.
    if MARCADOR not in corpo:
        erros.append(f"marcador {MARCADOR} ausente")
    elif not re.search(r"grep\s+-[a-zA-Z]*q[a-zA-Z]*\s+[\"']?" + MARCADOR, corpo):
        erros.append(
            f"marcador {MARCADOR} nao assertado via grep -q no log "
            "(echo do marcador nao prova boot)"
        )

    # 4. Image presente, nao-vazia, e e ela que o qemu boota.
    if re.search(r"-kernel\s+/dev/null\b", corpo):
        erros.append("-kernel /dev/null: kernel falso nao prova boot")
    var_image = re.search(r"(?m)^\s*(?:export\s+)?([A-Z_]*IMAGE[A-Z_]*)=[\"']?[^\s\"']*Image\b", corpo)
    teste_image = re.search(r"test\s+-[sf]\s+[\"']?([^\s\"']*Image|\$\{?[A-Z_]*IMAGE[A-Z_]*\}?)[\"']?", corpo)
    if not teste_image:
        erros.append("Image nao conferida: falta test -s/-f da Image antes do boot")
    elif "$" in teste_image.group(1) and not var_image:
        erros.append("test da Image usa variavel sem atribuicao para caminho .../Image")
    kernel_ref = re.search(r"-kernel\s+[\"']?([^\s\"']+)", corpo)
    if linhas_qemu and not kernel_ref:
        erros.append("qemu sem -kernel: nada bootado")
    elif kernel_ref and "Image" not in kernel_ref.group(1) and "IMAGE" not in kernel_ref.group(1):
        erros.append(f"-kernel nao referencia a Image: {kernel_ref.group(1)}")

    # set -e e a base do fail-closed no step de shell.
    if not re.search(r"\bset\s+-[a-zA-Z]*e", corpo):
        erros.append("sem set -e: falha de comando nao derruba o step")

    return erros


def main(argv: list[str]) -> int:
    caminho = Path(argv[1]) if len(argv) > 1 else Path(".github/workflows/qemu-smoke.yml")
    if not caminho.is_file():
        print(f"FAIL: workflow ausente: {caminho}", file=sys.stderr)
        return 1
    # script delegado mora na raiz do repo (workflow em .github/workflows/)
    raiz = caminho.resolve().parents[2] if caminho.parent.name == "workflows" else Path.cwd()
    script = raiz / "scripts" / "qemu-smoke-rodin.sh"
    script_texto = script.read_text(encoding="utf-8") if script.is_file() else None
    erros = validar(caminho.read_text(encoding="utf-8"), script_texto)
    if erros:
        for erro in erros:
            print(f"FAIL: {erro}", file=sys.stderr)
        return 1
    print(f"PASS: qemu-smoke fail-closed ({MARCADOR} assertado, Image conferida, sem mascara)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
