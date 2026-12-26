# w1-73-disp — checker DSI fail-closed (7.3)

**NAO-FLASHABLE, HW=0, `authorizes=false`, verdict BLOCKED.**
Offline, stdlib apenas. Sem push nesta lane.

- `matriz.json` — canônica: painel 1220×2712 (único dado conhecido),
  DSI `NAO_EXTRAIDO`, tudo null, gates `NAO-RODADO`.
- `check_dsi.py` — valida forma + aritmética exata (millihz, bandwidth
  DSI, DSC slice/chunk/razão ≤3:1, TE×modo, proveniência por fonte).
  Qualquer dúvida = FAIL (exit 1); sem argumentos = exit 2.
- `fixtures/` — 24 JSON de 1 linha: 4 pass de forma (sintéticas, não
  são timing do painel) + 20 fail, um motivo cada.
- `run.sh` — roda o checker na matriz + fixtures pass.

Uso: `./run.sh` ou `python3 check_dsi.py <arquivo.json> [...]`.
Testes: `python3 -m unittest tests.test_swarm_w1_73_disp` (da raiz).
Detalhe e política: `docs/swarm/w1-73-disp.md`.
