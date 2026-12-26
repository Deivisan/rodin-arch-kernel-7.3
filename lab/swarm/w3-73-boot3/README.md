# w3-73-boot3

Transições temporais e modos de falha do boot 7.3 rodin/MT6899
(X1 preloader→LK → X2 LK→kernel → X3 kernel→initramfs → X4 initramfs→root
→ X5 root→userspace, + X0 abort/rollback) + checker fail-closed.
**NÃO-FLASHABLE, HW0, `authorizes=false`, `STOP_BEFORE_FLASH`.**
Orçamentos `timing_ms` são tetos propostos, nunca medições.

- `boot3.py` — checker (rc 0=PASS sintético, 1=FAIL/erro, 2=uso/IO)
- `manifest.current.json` — estado real: FAIL errors=0 fails=44
- `manifest.example.json` — sintético, PASS de consistência interna
- `fixtures/neg-*.json` — 38 deltas negativos com código esperado

Doc completa: `docs/swarm/w3-73-boot3.md`. Testes:
`python3 -B -m unittest tests.test_swarm_w3_73_boot3 -v`
