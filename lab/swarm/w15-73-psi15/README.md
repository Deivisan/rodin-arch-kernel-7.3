# w15-73-psi15 — PSI: desenho de presença, sem pressão medida (BLOCKED)

**NAO-FLASHABLE, HW=0, `authorizes=false`, placar 54/190.** Inventário
offline de perguntas sobre presença de PSI (Pressure Stall Information)
no rodin/MT6899, kernel 7.3: superfícies, configuração, métricas,
gatilhos e consumidores — tudo `null`/`NAO-ALEGADO`. Nenhuma pressão foi
medida, nenhum arquivo PSI foi lido, nada executado em hardware.

- `psi15_model.py` — constantes canônicas + `build_inventory()`.
- `psi15_check.py` — checker fail-closed (stdlib): `python3 -B psi15_check.py inventario.json`
- `inventario.json` — forma BLOCKED pinada; `fixtures/` 1 PASS + negativas.
- `run.sh` — checker + testes só desta lane.
