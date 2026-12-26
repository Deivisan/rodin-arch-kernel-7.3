# w5-73-boot5

Proveniência e coerência cruzada de artefatos do boot 7.3 rodin/MT6899
(Z1 inventário → Z2 bindings → Z3 vbmeta → Z4 reprodutibilidade →
Z5 auditoria, + Z0 denylist) + checker fail-closed.
**NÃO-FLASHABLE, HW0, `authorizes=false`, `STOP_BEFORE_FLASH`.**
Geração única entre artefatos presentes (mistura stale é erro),
bindings e fingerprint do bundle recomputados; hoje nenhum artefato
presente, fingerprint vazio.

- `boot5_catalog.py` — gates, bloqueios, inventário e bindings canônicos
- `boot5_checker.py` — checker stdlib (rc 0=PASS sintético, 1=FAIL/erro, 2=uso/IO)
- `manifest.current.json` — estado real: FAIL errors=0 fails=48
- `manifest.example.json` — sintético, PASS de consistência interna
- `fixtures/neg-*.json` — 45 deltas negativos com código esperado

Doc completa: `docs/swarm/w5-73-boot5.md`. Testes:
`python3 -B -m unittest tests.test_swarm_w5_73_boot5 -v`
