# w7-73-regulator7

Checker offline fail-closed dos estados de suspensao/retomada de rails
(on/off/standby, retencao, wakeup, pai/filho, ordem inversa, resume
restaurando o normal). **NAO-FLASHABLE, HW=0, authorizes=false** —
nao le DTS/sysfs, nao boota, nao energiza, nao toca hardware/UFS.
MT6319: faixa conhecida nao e valor por OPP nem uv concreto.

- `regulator7_checker.py <fixture.json> [--json]`
  (exit 0 = `OFFLINE_PASS_GATE_OPEN`, 1 = FAIL, 2 = erro de leitura)
- `fixtures/` — 3 pass + 22 fail
- `run.sh` — fixtures + testes da lane
- Doc: `docs/swarm/w7-73-regulator7.md`
