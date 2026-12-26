# w1-73-overlay — checker DT overlay/dtbo fail-closed (7.3)

**NAO-FLASHABLE, HW=0, `authorizes=false`, verdict BLOCKED.**
Offline, stdlib apenas. Sem push nesta lane.

- `matriz.json` — canônica: overlay `NAO_EXTRAIDO`, tudo null,
  gates `NAO-RODADO`. Nenhum dtbo real do rodin é afirmado.
- `check_overlay.py` — valida forma + aritmética exata (cabeçalho
  FDT, fragments/target, phandles, `__fixups__`/`__local_fixups__`,
  compatible, base DTB, proveniência). Qualquer dúvida = FAIL
  (exit 1); sem argumentos = exit 2.
- `fixtures/` — 32 JSON de 1 linha: 4 pass de forma (sintéticas,
  não são overlay do rodin) + 28 fail, um motivo cada.
- `run.sh` — roda o checker na matriz + fixtures pass.

Uso: `./run.sh` ou `python3 check_overlay.py <arquivo.json> [...]`.
Testes: `python3 -m unittest tests.test_swarm_w1_73_overlay` (da raiz).
Detalhe e política: `docs/swarm/w1-73-overlay.md`.
