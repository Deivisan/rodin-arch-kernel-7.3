# w17-73-lock17 — file lock desenho: presença null, sem lock alegado

NAO-FLASHABLE, `NO_GO_LOCK17`, `prova_hw=0`, `authorizes=false`
(e `authorizes_flash/probe/write=false`). Eixo: desenhar o que seria
conferido de file locking exigindo **presença `null` honesto** no
rodin/MT6899 (nem presente nem ausente afirmado sem prova em
hardware) e **nenhum lock alegado** — métricas, suporte e syscall
sempre `null`, nem zero.

- `lock17_modelo.py` — constantes, matriz eixo×alvo e helpers.
- `lock17_gen.py` — gera os JSON do modelo (`--check` confere).
- `lock17_checker.py` — checker fail-closed multi-doc.
- `matriz.json`, `desenho.json`, `proibicoes.json` — docs juntos.
- `fixtures/` — 36 mutações adversariais, todas devem FAIL.

```bash
python3 -B lab/swarm/w17-73-lock17/lock17_checker.py
python3 -B -m unittest tests/test_swarm_w17_73_lock17.py -v
```

PASS = desenho coerente e ainda NO_GO; não é prova de presença, de
ausência, de lock ou de funcionamento no aparelho.
