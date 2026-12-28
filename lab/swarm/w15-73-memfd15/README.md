# w15-73-memfd15 — memfd: desenho de presença, sem fd alegado (BLOCKED)

> **Registro histórico (superseded):** o placar citado neste arquivo, 54/190 stale, é da época da lane; o vigente é **85,26% @04c4667 (162/190 @04c4667)**, teto 88,95% @04c4667, HW=0 — ver `docs/GATES-E-PLACAR.md`.

**NAO-FLASHABLE, HW=0, `authorizes=false`, placar 54/190.** Inventário
offline de perguntas sobre presença de memfd (`memfd_create`, flags,
seals, operações, consumidores) no rodin/MT6899, kernel 7.3 — tudo
`null`/`NAO-ALEGADO`. Nenhum fd foi criado, nenhum seal aplicado,
nada executado em hardware.

- `memfd15_model.py` — constantes canônicas + `build_inventory()`.
- `memfd15_check.py` — checker fail-closed (stdlib): `python3 -B memfd15_check.py inventario.json`
- `inventario.json` — forma BLOCKED pinada; `fixtures/` 1 PASS + negativas.
- `run.sh` — checker + testes só desta lane.
