# w2-73-clk2 — ccf_rate

Checker offline (NAO-FLASHABLE, HW=0%) de flags CCF de rate
(set_rate_parent/no_reparent/set_rate_gate/round_closest) +
prepare/enable. Ver `docs/swarm/w2-73-clk2.md`.

```sh
python3 lab/swarm/w2-73-clk2/ccf_rate.py lab/swarm/w2-73-clk2/fixtures/pass.json
python3 -m pytest tests/test_swarm_w2_73_clk2.py -q   # ou unittest
```
