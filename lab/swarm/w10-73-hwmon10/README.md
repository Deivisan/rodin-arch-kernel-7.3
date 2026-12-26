# w10-73-hwmon10 — desenho hwmon, nenhum cooler inventado

NAO-FLASHABLE, HW=0, cooling-maps=0 travado, `authorizes=false`
sempre. Nome proposto não é registro nem único, `hwmonN`/label
não são identidade, canais `temp1`/`temp2` em desenho sem
leitura/crit/alarm/fault (null, inclusive zero bloqueia),
unidade por tipo de canal, escrita hwmon fechada, nenhum canal
fan/pwm e nenhum cooler inventado.

- `hwmon10_checker.py <manifesto.json>` — exit 0 PASS estrutural /
  1 FAIL / 2 ilegível (fail-closed, multi-erro).
- `hwmon10_matrix.py` — constantes e `classificar_unidade()` puro.
- `atual-hwmon-desenho.json` — estado atual (PASS).
- `fixtures/` — 28 negativas.
- Doc: `docs/swarm/w10-73-hwmon10.md`; testes:
  `python3 -B -m unittest tests.test_swarm_w10_73_hwmon10`.
