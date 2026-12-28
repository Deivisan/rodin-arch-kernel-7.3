# w16-73-net16 — net core: desenho de presença, sem tráfego alegado (BLOCKED)

> **Registro histórico (superseded):** o placar citado neste arquivo, 54/190 stale, é da época da lane; o vigente é **85,26% @04c4667 (162/190 @04c4667)**, teto 88,95% @04c4667, HW=0 — ver `docs/GATES-E-PLACAR.md`.

**NAO-FLASHABLE, HW=0, `authorizes=false`, placar 54/190.** Inventário
offline de perguntas sobre presença do núcleo de rede (net core) no
rodin/MT6899, kernel 7.3: superfícies, configuração candidata,
subsistemas, filas, métricas e operações — tudo `null`/`NAO-ALEGADO`.
Nenhum tráfego foi gerado, nenhum contador lido, nada transmitido em
hardware. Não duplica w1-73-net (snapshot de interfaces), w3-73-net3
(plano de controle) nem w8-73-net8 (série temporal de
contadores/carrier): aqui é a presença do net core em si.

- `net16_matriz.py` — matriz canônica (superfícies/config/subsistemas/filas/métricas/regras/riscos).
- `net16_model.py` — `build_inventory()` + cobertura recomputável.
- `net16_check.py` — checker fail-closed (stdlib): `python3 -B net16_check.py inventario.json`
- `inventario.json` — forma BLOCKED pinada; `fixtures/` 1 PASS + negativas.
- `run.sh` — checker + testes só desta lane.
