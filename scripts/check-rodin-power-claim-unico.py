#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Claim unico de compatible power/thermal (rodin 7.3, HW=0).

Achado vigia-2003 lane8 @a28ec94: "mediatek,mt6375-gauge" e
reivindicado por DOIS platform drivers -- o filho do MFD
(drivers/mfd/mt6375-rodin.c, MFD_MT6375_RODIN=m no defconfig) e o
esqueleto de bateria (drivers/power/supply/rodin-battery-diag.c,
BATTERY_RODIN_DIAG pinado off). Os checkers existentes so olham
cada driver isolado (bateria-et7480 exige a lista do diag;
test_mt6375 exige os filhos do MFD); nenhum cruza os dois.
Com os dois simbolos ligados, o bind vira corrida de registro e o
alias OF de autoload dos dois modulos colide: qual probe recusa
primeiro passa a ser ordem de carga, nao contrato. Ambos sao
fail-closed e o no segue disabled (charger HW quebrado, zero
flip), entao o risco hoje e de contrato, nao de atuacao -- mas
ligar BATTERY_RODIN_DIAG sem resolver o claim nao pode passar
silencioso.

Gate (fail-closed, so leitura, sem flip):
  - conjunto de claims .compatible dos drivers power/mfd/thermal
    rodin: duplicado so o par conhecido do gauge, exatamente
    nesses dois arquivos; terceiro reivindicante ou duplicado
    novo reprova. Resolver o duplicado (sobrar um) passa.
  - co-habilitacao proibida: nenhum config (defconfig, seed-off,
    fragmentos power/charger) liga BATTERY_RODIN_DIAG e
    MFD_MT6375_RODIN ao mesmo tempo (=y/=m nos dois = FAIL).
  - arquivo ausente = FAIL (nunca PASS por omissao).

Uso: check-rodin-power-claim-unico.py [tree-root]
Exit: 0 PASS, 1 bloqueado.
"""
import pathlib
import re
import sys

ROOT = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else \
    pathlib.Path(__file__).resolve().parents[1]

DRIVERS = [
    "drivers/mfd/mt6375-rodin.c",
    "drivers/mfd/mt6363-rodin.c",
    "drivers/power/supply/rodin-battery-diag.c",
    "drivers/power/supply/mt6363-charger-rodin.c",
    "drivers/thermal/mt6899-lvts.c",
]
CONFIGS = [
    "arch/arm64/configs/rodin_defconfig",
    "arch/arm64/configs/seed-off.config",
    "arch/arm64/configs/rodin-73-power-fonte-unica.config",
    "arch/arm64/configs/rodin-73-power-failclosed.config",
    "arch/arm64/configs/rodin-73-charger-battery.config",
]
# Unico duplicado tolerado enquanto nao resolvido: compatible ->
# conjunto exato de arquivos reivindicantes.
KNOWN_DUP = {
    "mediatek,mt6375-gauge": {
        "drivers/mfd/mt6375-rodin.c",
        "drivers/power/supply/rodin-battery-diag.c",
    },
}
SYMBOLS = ("BATTERY_RODIN_DIAG", "MFD_MT6375_RODIN")
CLAIM = re.compile(r'\.compatible\s*=\s*"([^"]+)"')


def check(texts):
    """texts: {path: conteudo}. Lista de erros; vazia = PASS."""
    errs = []
    claims = {}
    for path in DRIVERS:
        if path not in texts:
            errs.append(f"{path}: ausente (fail-closed)")
            continue
        for compat in CLAIM.findall(texts[path]):
            claims.setdefault(compat, set()).add(path)
    for compat, files in sorted(claims.items()):
        if len(files) > 1 and files != KNOWN_DUP.get(compat):
            errs.append(
                f"claim duplicado nao tolerado: {compat} em "
                f"{sorted(files)} (conhecido: "
                f"{sorted(KNOWN_DUP.get(compat, set()))})")
    for path in CONFIGS:
        if path not in texts:
            errs.append(f"{path}: ausente (fail-closed)")
            continue
        on = [s for s in SYMBOLS
              if re.search(rf"^CONFIG_{s}=[ym]$", texts[path], re.M)]
        if len(on) == len(SYMBOLS):
            errs.append(
                f"{path}: co-habilitacao {on} com claim duplicado "
                f"do gauge nao resolvido (bind/autoload ambiguo)")
    return errs


def main():
    texts = {}
    for path in DRIVERS + CONFIGS:
        f = ROOT / path
        if f.is_file():
            texts[path] = f.read_text(errors="replace")
    errs = check(texts)
    for e in errs:
        print(f"FAIL power-claim-unico: {e}")
    if errs:
        return 1
    print("OK power-claim-unico: duplicado so o par conhecido do "
          "gauge, sem co-habilitacao (HW=0, sem flip)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
