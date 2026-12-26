# w1-73-boot

Matriz gate × evidência (G0–G5) do boot 7.3 rodin/MT6899 + checker
fail-closed. **NÃO-FLASHABLE, HW0, `authorizes=false`, `STOP_BEFORE_FLASH`.**

- `boot.py` — checker (rc 0=PASS sintético, 1=FAIL/erro, 2=uso/IO)
- `manifest.current.json` — estado real: FAIL errors=0 fails=39
- `manifest.example.json` — sintético, PASS de consistência interna
- `fixtures/neg-*.json` — 22 deltas negativos com código esperado

Doc completa: `docs/swarm/w1-73-boot.md`. Testes:
`python3 -B -m unittest tests.test_swarm_w1_73_boot -v`
