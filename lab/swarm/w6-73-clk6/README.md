# w6-73-clk6 — specifiers OF + assigned-clocks (offline)

NAO-FLASHABLE, HW=0%, `authorizes=false` sempre. Modelo
sintético/declarado da resolução OF de clocks (provider
`#clock-cells` 0/1, deferred probe) e dos defaults
`assigned-clocks/-parents/-rates` com rollback — não é captura de
DTS/HW, não lê `/sys`, não boota.

```sh
python3 clk6_assigned.py fixtures/pass.json
python3 clk6_assigned.py fixtures/pass.json --expect-head <sha256>
```

Veredito máximo `OFFLINE_PASS_GATE_OPEN` (gate real aberto:
`gate_real_closed=false`). Fixtures: 4 pass + 32 fail de 1 defeito.
Detalhe em `docs/swarm/w6-73-clk6.md`; testes em
`tests/test_swarm_w6_73_clk6.py`.
