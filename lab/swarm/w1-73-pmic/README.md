# w1-73-pmic — checker PMIC fail-closed (7.3)

**NAO-FLASHABLE, HW=0, `authorizes=false`, verdict BLOCKED.**
Offline, stdlib apenas. Sem push nesta lane.

- `matriz.json` — canônica: SoC MT6899 (único dado conhecido),
  PMIC `NAO_EXTRAIDO`, tudo null, gates `NAO-RODADO`.
- `check_pmic.py` — valida forma + aritmética exata (grade de
  tensão/passo, buck/LDO só abaixam, endereço SPMI/I2C, rails
  únicos e ordenados, proveniência por fonte). Qualquer dúvida =
  FAIL (exit 1); sem argumentos = exit 2.
- `fixtures/` — 27 JSON de 1 linha: 4 pass de forma (sintéticas,
  não são chip/rail do rodin) + 23 fail, um motivo cada.
- `run.sh` — roda o checker na matriz + fixtures pass.

Uso: `./run.sh` ou `python3 check_pmic.py <arquivo.json> [...]`.
Testes: `python3 -m unittest tests.test_swarm_w1_73_pmic` (da raiz).
Detalhe e política: `docs/swarm/w1-73-pmic.md`.
