# w16-73-slab16 — SLAB/SLUB desenho: presença null, sem cache medido

NAO-FLASHABLE, `NO_GO_SLAB16`, `prova_hw=0`, `authorizes=false`
(e `authorizes_flash/probe/write=false`). Eixo: desenhar o que seria
conferido do alocador SLAB/SLUB exigindo **presença `null` honesto**
no rodin/MT6899 (nem presente nem ausente afirmado sem prova em
hardware) e **nenhum cache medido alegado** — métricas, config e
sysfs sempre `null`, nem zero.

- `slab16_modelo.py` — constantes, matriz eixo×alvo e helpers.
- `slab16_gen.py` — gera os JSON do modelo (`--check` confere).
- `slab16_checker.py` — checker fail-closed multi-doc.
- `matriz.json`, `desenho.json`, `proibicoes.json` — docs juntos.
- `fixtures/` — 36 mutações adversariais, todas devem FAIL.

```bash
python3 -B lab/swarm/w16-73-slab16/slab16_checker.py
python3 -B -m unittest tests/test_swarm_w16_73_slab16.py -v
```

PASS = desenho coerente e ainda NO_GO; não é prova de presença, de
ausência, de cache medido ou de funcionamento no aparelho.
