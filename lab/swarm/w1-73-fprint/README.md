# w1-73-fprint — checker fingerprint fail-closed (7.3)

**NAO-FLASHABLE, HW=0, `authorizes=false`, verdict BLOCKED.**
Offline, stdlib apenas. Sem push nesta lane.

- `matriz.json` — canônica: sensor `NAO_EXTRAIDO`, tudo null,
  gates `NAO-RODADO` (vendor/reg/GPIO reais não extraídos).
- `check_fprint.py` — valida forma (vendor/compatible, SPI xor I2C,
  GPIOs distintos, IRQ, alimentação µV, TEE/MiTEE, proveniência) e
  privacidade (nenhum dado/operação biométrica no manifesto).
  Qualquer dúvida = FAIL (exit 1); sem argumentos = exit 2.
- `fixtures/` — 28 JSON de 1 linha: 4 pass de forma (sintéticas,
  não são o sensor do rodin) + 24 fail, um motivo cada.
- `run.sh` — roda o checker na matriz + fixtures pass.

Uso: `./run.sh` ou `python3 check_fprint.py <arquivo.json> [...]`.
Testes: `python3 -m unittest tests.test_swarm_w1_73_fprint` (da raiz).
Detalhe e política: `docs/swarm/w1-73-fprint.md`.
