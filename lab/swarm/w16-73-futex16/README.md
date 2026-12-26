# w16-73-futex16 — futex desenho: presença null, sem contenção alegada

NAO-FLASHABLE, `NO_GO_FUTEX16`, `prova_hw=0`, `authorizes=false`
(e `authorizes_flash/probe/write=false`). Eixo: desenhar o que seria
conferido do futex exigindo **presença `null` honesto** no
rodin/MT6899 (nem presente nem ausente afirmado sem prova em
hardware) e **nenhuma contenção alegada** — métricas, config e
syscall sempre `null`, nem zero.

- `futex16_modelo.py` — constantes, matriz eixo×alvo e helpers.
- `futex16_gen.py` — gera os JSON do modelo (`--check` confere).
- `futex16_checker.py` — checker fail-closed multi-doc.
- `matriz.json`, `desenho.json`, `proibicoes.json` — docs juntos.
- `fixtures/` — 36 mutações adversariais, todas devem FAIL.

```bash
python3 -B lab/swarm/w16-73-futex16/futex16_checker.py
python3 -B -m unittest tests/test_swarm_w16_73_futex16.py -v
```

PASS = desenho coerente e ainda NO_GO; não é prova de presença, de
ausência, de contenção ou de funcionamento no aparelho.
