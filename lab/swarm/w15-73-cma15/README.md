# w15-73-cma15 — CMA: desenho de presença, sem pool medido (BLOCKED)

> **Registro histórico (superseded):** o placar citado neste arquivo, 54/190 stale, é da época da lane; o vigente é **85,26% @04c4667 (162/190 @04c4667)**, teto 88,95% @04c4667, HW=0 — ver `docs/GATES-E-PLACAR.md`.

**NAO-FLASHABLE, HW=0, `authorizes=false`, placar 54/190.** Inventário
offline de perguntas sobre presença do CMA (Contiguous Memory Allocator)
no rodin/MT6899, kernel 7.3: superfícies, configuração candidata,
áreas, métricas de pool e operações — tudo `null`/`NAO-ALEGADO`.
Nenhum pool foi medido, nenhuma área foi lida, nada alocado em hardware.
Não duplica mm14 (relações pool/ION/heaps): aqui é a presença do
subsistema em si, antes de qualquer relação ou alocação.

- `cma15_matriz.py` — matriz canônica (superfícies/config/áreas/métricas/regras/riscos).
- `cma15_model.py` — `build_inventory()` + cobertura recomputável.
- `cma15_check.py` — checker fail-closed (stdlib): `python3 -B cma15_check.py inventario.json`
- `inventario.json` — forma BLOCKED pinada; `fixtures/` 1 PASS + negativas.
- `run.sh` — checker + testes só desta lane.
