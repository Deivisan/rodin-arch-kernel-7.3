# w1-73-therm — LVTS gate de proveniência / coleta RO

NAO-FLASHABLE, HW0. LVTS segue disabled, `channel=null`;
`authorizes_flip=false` sempre. Ver `docs/swarm/w1-73-therm.md`.

- `checker.py <bundle.json>` — checker fail-closed multi-erro offline.
- `matrix.py` — allowlists, faixas e matriz gate×evidência.
- `atual-lvts-disabled.json` — estado real atual (coerente, sem flip).
- `fixtures/` — 21 casos com expectativa declarada (≥12 exigidas).
- Testes: `tests/test_swarm_w1_73_therm.py`.
