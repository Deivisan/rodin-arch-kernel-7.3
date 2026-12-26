# w15-73-memfd15 — memfd: desenho de presença, sem fd alegado (BLOCKED)

**NAO-FLASHABLE, HW=0, `authorizes=false`, placar 54/190.** Inventário
offline de perguntas sobre presença de memfd (`memfd_create`, flags,
seals, operações, consumidores) no rodin/MT6899, kernel 7.3 — tudo
`null`/`NAO-ALEGADO`. Nenhum fd foi criado, nenhum seal aplicado,
nada executado em hardware.

- `memfd15_model.py` — constantes canônicas + `build_inventory()`.
- `memfd15_check.py` — checker fail-closed (stdlib): `python3 -B memfd15_check.py inventario.json`
- `inventario.json` — forma BLOCKED pinada; `fixtures/` 1 PASS + negativas.
- `run.sh` — checker + testes só desta lane.
