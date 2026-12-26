# w6-73-therm6 — falha de leitura: desconhecido não é frio

NAO-FLASHABLE, HW=0, cooling-maps=0, `authorizes=false` sempre.
Erro/sentinela/stale/ausente/fora-de-faixa nunca viram número
frio: veredito `desconhecida`, sem reuso, clamp, interpolação,
média com erro ou ação térmica inventada. Nenhum cooler/trip
inventado, zero escrita sysfs.

- `therm6_checker.py <manifesto.json>` — exit 0 PASS estrutural /
  1 FAIL / 2 ilegível (fail-closed, multi-erro).
- `therm6_matrix.py` — constantes e `classificar()` puro.
- `atual-desconhecido-nao-e-frio.json` — estado atual (PASS).
- `fixtures/` — 26 negativas.
- Doc: `docs/swarm/w6-73-therm6.md`; testes:
  `python3 -B -m unittest tests.test_swarm_w6_73_therm6`.
