# w15-73-mglru15 — MGLRU desenho: presença null, sem reclaim medido

NAO-FLASHABLE, `NO_GO_MGLRU15`, `prova_hw=0`, `authorizes=false`
(e `authorizes_flash/probe/write=false`). Eixo: desenhar o que seria
conferido do MGLRU exigindo **presença `null` honesto** no
rodin/MT6899 (nem presente nem ausente afirmado sem prova em
hardware) e **nenhum reclaim medido alegado** — métricas, config e
sysfs sempre `null`, nem zero.

- `mglru15_modelo.py` — constantes, matriz eixo×alvo e helpers.
- `mglru15_gen.py` — gera os JSON do modelo (`--check` confere).
- `mglru15_checker.py` — checker fail-closed multi-doc.
- `matriz.json`, `desenho.json`, `proibicoes.json` — docs juntos.
- `fixtures/` — 36 mutações adversariais, todas devem FAIL.

```bash
python3 -B lab/swarm/w15-73-mglru15/mglru15_checker.py
python3 -B -m unittest tests/test_swarm_w15_73_mglru15.py -v
```

PASS = desenho coerente e ainda NO_GO; não é prova de presença, de
ausência, de reclaim medido ou de funcionamento no aparelho.
