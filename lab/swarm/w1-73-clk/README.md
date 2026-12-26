# w1-73-clk — topckgen (offline, NAO-FLASHABLE, HW=0%)

Checker: `python3 topckgen.py fixtures/pass.json [--json] [--expect-head HEX]`
(exit 0 = `OFFLINE_PASS_GATE_OPEN`, 1 = FAIL, 2 = leitura).
Doc completa: `docs/swarm/w1-73-clk.md`. Testes:
`python3 -m unittest tests.test_swarm_w1_73_clk` na raiz do repo.
Fixtures: 3 pass + 20 fail de exatamente 1 defeito. QEMU só declarado
≤60s, não executado. Gate real nunca fecha aqui; sem âncora externa
`external_anchor` bloqueia.
