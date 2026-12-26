# w16-73-pagecache16 — page cache desenho: presença null, sem hit/writeback

NAO-FLASHABLE, `NO_GO_PAGECACHE16`, `prova_hw=0`, `authorizes=false`
(e `authorizes_flash/probe/write=false`). Eixo: desenhar o que seria
conferido do page cache exigindo **presença `null` honesto** no
rodin/MT6899 (nem presente nem ausente afirmado sem prova em
hardware) e **nenhum hit nem writeback alegado** — métricas,
sysctls e vmstat sempre `null`, nem zero.

- `pagecache16_modelo.py` — constantes, matriz eixo×alvo e helpers.
- `pagecache16_gen.py` — gera os JSON do modelo (`--check` confere).
- `pagecache16_checker.py` — checker fail-closed multi-doc.
- `matriz.json`, `desenho.json`, `proibicoes.json` — docs juntos.
- `fixtures/` — 39 mutações adversariais, todas devem FAIL.

```bash
python3 -B lab/swarm/w16-73-pagecache16/pagecache16_checker.py
python3 -B -m unittest tests/test_swarm_w16_73_pagecache16.py -v
```

PASS = desenho coerente e ainda NO_GO; não é prova de presença, de
ausência, de hit, de writeback ou de funcionamento no aparelho.
