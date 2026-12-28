# w16-73-softirq16 — softirq/tasklet: desenho de presença, sem latência alegada (BLOCKED)

> **Registro histórico (superseded):** o placar citado neste arquivo, 54/190 stale, é da época da lane; o vigente é **85,26% @04c4667 (162/190 @04c4667)**, teto 88,95% @04c4667, HW=0 — ver `docs/GATES-E-PLACAR.md`.

**NAO-FLASHABLE, HW=0, `authorizes=false`, placar 54/190.** Inventário
offline de perguntas sobre presença do bottom-half softirq/tasklet no
rodin/MT6899, kernel 7.3: superfícies, configuração candidata, vetores,
tasklets, métricas e operações — tudo `null`/`NAO-ALEGADO`. Nenhuma
contagem foi lida, nenhuma latência alegada, nada disparado em hardware.
Não duplica irq12 (affinity/wake/GIC), sched9 nem timer12: aqui é a
presença do subsistema softirq/tasklet em si.

- `softirq16_matriz.py` — matriz canônica (superfícies/config/vetores/tasklets/métricas/regras/riscos).
- `softirq16_model.py` — `build_inventory()` + cobertura recomputável.
- `softirq16_check.py` — checker fail-closed (stdlib): `python3 -B softirq16_check.py inventario.json`
- `inventario.json` — forma BLOCKED pinada; `fixtures/` 1 PASS + negativas.
- `run.sh` — checker + testes só desta lane.
