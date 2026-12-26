# w1-73-gpio

Checker fail-closed do contrato GPIO linha × consumidor (Linux 7.3,
**NAO-FLASHABLE, HW=0, authorizes=false**).

Uso: `python3 check_gpio.py fixtures/pass-minimo.json` (rc 0=pass,
1=fail, 2=leitura/uso). Fixtures sintéticas em `fixtures/`
(3 pass, 23 fail). Doc: `docs/swarm/w1-73-gpio.md`.
Testes: `tests/test_swarm_w1_73_gpio.py`.
