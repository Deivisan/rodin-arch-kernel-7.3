# w3-73-placar3 — ledger de deltas do placar 7.3

> **Registro histórico (superseded):** o placar citado neste arquivo, 54/190 stale, é da época da lane; o vigente é **85,26% @04c4667 (162/190 @04c4667)**, teto 88,95% @04c4667, HW=0 — ver `docs/GATES-E-PLACAR.md`.

NAO-FLASHABLE. Baseline pinada offline 54/190 = 28,42%, HW 0/190,
0 deltas registrados (esta lane não traz prova nova).

- `manifest.json` — placar honesto (gerado por `gen_fixtures.py`)
- `check_placar3.py` — checker fail-closed do ledger:
  `current == baseline + sum(deltas)`, célula única, fonte ≠ re-auditor
  ≠ placar, evidência rc=0 + sha256 completo, delta HW sempre FAIL
- `fixtures/` — 3 pass (honesto, crédito e retração sintéticos) + fails
- Doc: `docs/swarm/w3-73-placar3.md` · Testes:
  `tests/test_swarm_w3_73_placar3.py`

```sh
lab/swarm/w3-73-placar3/run.sh
```
