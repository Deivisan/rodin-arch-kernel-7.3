# w5-73-placar5 — representação/granularidade do placar 7.3

> **Registro histórico (superseded):** o placar citado neste arquivo, 54/190 stale, é da época da lane; o vigente é **85,26% @04c4667 (162/190 @04c4667)**, teto 88,95% @04c4667, HW=0 — ver `docs/GATES-E-PLACAR.md`.

Kernel 7.3 **NAO-FLASHABLE**, HW=0, `authorizes=false`. Placar pinado
**28,42% = 54/190 offline**; esta lane não move número nem concede
crédito — audita como o número pode ser citado sem inflar (ver
`docs/swarm/w5-73-placar5.md`).

```sh
python3 -B lab/swarm/w5-73-placar5/check_placar5.py   # rc=0 PASS / rc=3 BLOCKED
python3 -B -m unittest tests.test_swarm_w5_73_placar5 -v
# ou: lab/swarm/w5-73-placar5/run.sh
```

Módulos únicos prefixados `placar5_` (`placar5_core.py`,
`placar5_gen_fixtures.py`) + `check_placar5.py`, `manifest.json`,
`fixtures/` (1 pass + 30 fail).
