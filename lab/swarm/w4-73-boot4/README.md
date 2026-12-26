# w4-73-boot4

Recuperação e diagnóstico offline do boot 7.3 rodin/MT6899
(Y1 classificar → Y2 preservar evidência RO → Y3 retry só transitório →
Y4 safe-state → Y5 escalar, + Y0 denylist) + checker fail-closed.
**NÃO-FLASHABLE, HW0, `authorizes=false`, `STOP_BEFORE_FLASH`.**
Tabela de decisão só para (`STOP_AND_PRESERVE`/`STOP_AND_ESCALATE`);
retry atual `max_attempts=0`.

- `boot4.py` — checker (rc 0=PASS sintético, 1=FAIL/erro, 2=uso/IO)
- `manifest.current.json` — estado real: FAIL errors=0 fails=46
- `manifest.example.json` — sintético, PASS de consistência interna
- `fixtures/neg-*.json` — 48 deltas negativos com código esperado

Doc completa: `docs/swarm/w4-73-boot4.md`. Testes:
`python3 -B -m unittest tests.test_swarm_w4_73_boot4 -v`
