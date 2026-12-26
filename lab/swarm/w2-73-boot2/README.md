# w2-73-boot2

Contratos de handoff da cadeia de boot 7.3 rodin/MT6899
(H1 imagem → H2 LK → H3 kernel inicial → H4 userspace, + H0 autorização
e H5 rollback/abort) + checker fail-closed.
**NÃO-FLASHABLE, HW0, `authorizes=false`, `STOP_BEFORE_FLASH`.**

- `boot2.py` — checker (rc 0=PASS sintético, 1=FAIL/erro, 2=uso/IO)
- `manifest.current.json` — estado real: FAIL errors=0 fails=42
- `manifest.example.json` — sintético, PASS de consistência interna
- `fixtures/neg-*.json` — 27 deltas negativos com código esperado

Doc completa: `docs/swarm/w2-73-boot2.md`. Testes:
`python3 -B -m unittest tests.test_swarm_w2_73_boot2 -v`
