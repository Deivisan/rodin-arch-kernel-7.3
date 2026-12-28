# w16-73-sched16 — scheduler core desenho: presença null, sem latência alegada

> **Registro histórico (superseded):** o placar citado neste arquivo, 54/190 stale, é da época da lane; o vigente é **85,26% @04c4667 (162/190 @04c4667)**, teto 88,95% @04c4667, HW=0 — ver `docs/GATES-E-PLACAR.md`.

NAO-FLASHABLE, `NO_GO_SCHED16`, `prova_hw=0`, `authorizes=false`
(e `authorizes_flash/probe/write=false`), placar 54/190 delta 0.
Eixo novo, sem duplicar w9-73-sched9 (EAS/energy-model/capacidade/
uclamp): o desenho é o núcleo do escalonador — classes
fair/RT/deadline/ext, preempção, PELT, schedstat, debugfs sched e
migração/balanceamento — exigindo **presença `null` honesto** no
rodin/MT6899 (nem presente nem ausente sem prova em hardware) e
**nenhuma latência alegada** — wakeup/migração/preempção/jitter
sempre `null`, nem zero.

- `sched16_modelo.py` — constantes, matriz eixo×alvo e helpers.
- `sched16_gen.py` — gera os JSON do modelo (`--check` confere).
- `sched16_checker.py` — checker fail-closed multi-doc.
- `matriz.json`, `desenho.json`, `proibicoes.json` — docs juntos.
- `fixtures/` — 46 mutações adversariais, todas devem FAIL.

```bash
python3 -B lab/swarm/w16-73-sched16/sched16_checker.py
python3 -B -m unittest tests/test_swarm_w16_73_sched16.py -v
```

PASS = desenho coerente e ainda NO_GO; não é prova de presença, de
ausência, de latência ou de funcionamento no aparelho.
