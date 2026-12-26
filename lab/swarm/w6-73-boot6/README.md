# w6-73-boot6

Mapa de memória/orçamento de regiões do boot 7.3 rodin/MT6899
(R1 inventário → R2 geometria → R3 orçamento → R4 proteção →
R5 auditoria, + R0 denylist) + checker fail-closed.
**NÃO-FLASHABLE, HW0, `authorizes=false`, `STOP_BEFORE_FLASH`.**
Intervalos sem overlap, guard gap, alinhamento, tetos e totais
recomputados; offsets são proposta abstrata em KiB, não o mapa real
do aparelho — hoje nenhuma região mapeada, totais zerados.

- `boot6_catalog.py` — gates, bloqueios, regiões/donos/tetos canônicos
- `boot6_checker.py` — checker stdlib (rc 0=PASS sintético, 1=FAIL/erro, 2=uso/IO)
- `manifest.current.json` — estado real: FAIL errors=0 fails=46
- `manifest.example.json` — sintético, PASS de consistência interna
- `fixtures/neg-*.json` — 48 deltas negativos com código esperado

Doc completa: `docs/swarm/w6-73-boot6.md`. Testes:
`python3 -B -m unittest tests.test_swarm_w6_73_boot6 -v`
