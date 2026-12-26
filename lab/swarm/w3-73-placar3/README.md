# w3-73-placar3 — ledger de deltas do placar 7.3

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
