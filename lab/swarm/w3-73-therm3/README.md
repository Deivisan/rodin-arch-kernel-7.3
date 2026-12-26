# w3-73-therm3 — reconciliação crit offline × vivo (v2 endurecida)

NAO-FLASHABLE, prova HW=0, `authorizes_flip=false` sempre — inclusive
em PASS estrutural e com gate textual completo.

- `check_crit_reconcile.py manifesto.json [--json]` — valida o ledger
  offline 7.3 (LVTS disabled, cpu/gpu canais 0/1 placeholder, crit
  placeholder 125000 mC, histerese 2000, cooling-maps=0, polling
  1000/250 dormente) × vivo 6.6 fixado no medido (57 zonas,
  17 registradas, 29 LVTS + 11 vtskin ausentes, crit 119000 mC,
  cooling-maps=0, polling 0/0). Delta +6000 mC. Exit 0/1/2.
- `atual-reconciliado.json` — estado real: PASS com avisos
  (placeholder dormente, maps=0, polling dormente, sem flip).
- `fixtures/01..22` — 2 PASS (atual, desenho sintético declarado) e
  20 FAIL: adotar placeholder, flip com gate sintético/textual,
  bool≠int, status inválido/implícito, vivo reescrito, zona
  duplicada, chave desconhecida/proibida, crit baixo adotado,
  cooling negativo/string/sem prova, polling passivo>polling,
  envelope flashable, evidência mock, histerese/origem, vivo
  divergente, bundle vazio, gate em sintético, prova ambígua.

Detalhe, furos da v1 fechados e decisão: `docs/swarm/w3-73-therm3.md`.
Testes: `python3 -B -m unittest tests.test_swarm_w3_73_therm3`.
