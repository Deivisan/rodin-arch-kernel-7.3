# w4-73-disp4 — fusão/quorum DSI timing/link/DSC (7.3)

**NAO-FLASHABLE, HW=0, `authorizes=false`, verdict BLOCKED.**
Offline, stdlib apenas. Sem push nesta lane.

- `matriz.json` — canônica: painel 1220×2712 (único dado conhecido),
  `SEM_FONTES`, tudo null, gates `NAO-RODADO`.
- `check_fusao_dsi.py` — recalcula a fusão de observações parciais
  (quorum ≥2 por campo, maioria 2×1 é CONFLITO, cruzados
  bandwidth/bpp) e exige o `resultado` declarado idêntico ao
  recalculado. Qualquer dúvida = FAIL (exit 1); sem argumentos =
  exit 2.
- `fixtures/` — 36 JSON de 1 linha: 10 pass de forma (sintéticas,
  não são timing do painel) + 26 fail, um motivo cada.
- `run.sh` — roda o checker na matriz + fixtures pass.

Uso: `./run.sh` ou `python3 check_fusao_dsi.py <arquivo.json> [...]`.
Testes: `python3 -m unittest tests.test_swarm_w4_73_disp4` (da raiz).
Detalhe e política: `docs/swarm/w4-73-disp4.md`.
