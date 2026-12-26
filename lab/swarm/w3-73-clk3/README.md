# w3-73-clk3 — notifier_phase

Checker offline (NAO-FLASHABLE, HW=0%) de notifier CCF
(PRE/POST/ABORT_RATE_CHANGE com veto+rollback) + phase/duty.
Ver `docs/swarm/w3-73-clk3.md`.

```sh
python3 lab/swarm/w3-73-clk3/notifier_phase.py lab/swarm/w3-73-clk3/fixtures/pass.json
python3 -m pytest tests/test_swarm_w3_73_clk3.py -q   # ou unittest
```
