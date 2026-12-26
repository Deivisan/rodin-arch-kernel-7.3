# w5-73-modem5

Cadeia de custódia de evidências sintéticas do modem (rodin/MT6899,
Linux 7.3). NAO-FLASHABLE, HW=0, NVRAM sagrada só
`none`/`metadata_only`, `authorizes_*=false`.

- `modem5_matrix.py` — política (kinds/origens, quorum, revogação).
- `modem5_checker.py` — checker fail-closed + CLI
  (`0`=PASS, `1`=FAIL, `2`=ilegível/ausente).
- `fixtures/` — 53 casos sintéticos (4 pass, 49 fail).

Detalhe e relação com w1–w4 em `docs/swarm/w5-73-modem5.md`;
testes em `tests/test_swarm_w5_73_modem5.py`. Passar no checker
não autoriza execução, reset, escrita nem flash.
