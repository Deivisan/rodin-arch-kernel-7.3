#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Guarda fail-closed input/haptics do rodin (MT6899), NAO-FLASHABLE.

Le o DTS descompilado do DTB (stdin ou arquivo) e reprova se:
  - nao houver no gpio-keys e no pwm-vibrator descritos; ou
  - qualquer no gpio-keys/gpio-keys-polled/pwm-vibrator/
    awinic,aw86927 estiver sem status = "disabled" -- inclusive
    sem status nenhum, que o OF trata como habilitado e que a
    contagem literal de status = "okay" do mini-build nao ve.
"""
import re
import sys

ALVOS = {"gpio-keys", "gpio-keys-polled", "pwm-vibrator",
         "awinic,aw86927"}
OBRIGATORIOS = {"gpio-keys", "pwm-vibrator"}


def nos(texto):
    """(compatibles, status) de cada no, props so do nivel direto."""
    pilha, achados = [], []
    for linha in texto.splitlines():
        linha = linha.strip()
        if linha.endswith("{"):
            pilha.append({"compatible": [], "status": None})
        elif linha.startswith("}"):
            if pilha:
                achados.append(pilha.pop())
        elif pilha:
            m = re.match(r'compatible\s*=\s*(.+);', linha)
            if m:
                pilha[-1]["compatible"] = re.findall(r'"([^"]+)"', m.group(1))
            m = re.match(r'status\s*=\s*"([^"]+)"\s*;', linha)
            if m:
                pilha[-1]["status"] = m.group(1)
    return achados


def main():
    texto = open(sys.argv[1]).read() if len(sys.argv) > 1 else sys.stdin.read()
    vistos = set()
    for no in nos(texto):
        alvos = ALVOS & set(no["compatible"])
        if not alvos:
            continue
        vistos |= alvos
        if no["status"] != "disabled":
            print(f"FAIL input-haptics: {sorted(alvos)} status="
                  f"{no['status']!r} (esperado 'disabled'; sem status "
                  f"o OF habilita e o probe roda)", file=sys.stderr)
            return 1
    faltam = OBRIGATORIOS - vistos
    if faltam:
        print(f"FAIL input-haptics: no(s) ausente(s) {sorted(faltam)} "
              f"(descricao disabled obrigatoria, nao apagar)",
              file=sys.stderr)
        return 1
    print("input-haptics OK: gpio-keys + pwm-vibrator disabled, "
          "nenhum alvo sem status")
    return 0


if __name__ == "__main__":
    sys.exit(main())
