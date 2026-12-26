# w5-73-clk5 — PLL lock frac-N/integer-N + SSC + timeout (offline, NAO-FLASHABLE, HW=0%)

Checker: `python3 clk5_pll_lock.py fixtures/pass.json [--json] [--expect-head HEX]`

Exit 0 só com `OFFLINE_PASS_GATE_OPEN` (gate real segue aberto,
`authorizes=false`). Fixtures: 4 pass + 33 fail de 1 defeito = 1 erro.
Detalhe em `docs/swarm/w5-73-clk5.md`; testes em
`tests/test_swarm_w5_73_clk5.py`.
