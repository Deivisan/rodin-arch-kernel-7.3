# w16-73-workqueue16 — workqueue: desenho de presença, sem worker alegado (BLOCKED)

**NAO-FLASHABLE, HW=0, `authorizes=false`, placar 54/190.** Inventário
offline de perguntas sobre presença de workqueue (filas de sistema,
flags, operações, consumidores) no rodin/MT6899, kernel 7.3 — tudo
`null`/`NAO-ALEGADO`. Nenhum worker foi criado, nenhum work
enfileirado, nada executado em hardware.

- `workqueue16_model.py` — constantes canônicas + `build_inventory()`.
- `workqueue16_check.py` — checker fail-closed (stdlib): `python3 -B workqueue16_check.py inventario.json`
- `inventario.json` — forma BLOCKED pinada; `fixtures/` 1 PASS + negativas.
- `run.sh` — checker + testes só desta lane.
