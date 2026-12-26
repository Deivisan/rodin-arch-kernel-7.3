# w3-73-wifi3 — ciclo de vida Wi-Fi p/ kernel 7.3 (rodin)

**NAO-FLASHABLE, HW0/offline.** Owns: `lab/swarm/w3-73-wifi3/**`,
`docs/swarm/w3-73-wifi3.md`, `tests/test_swarm_w3_73_wifi3.py`.

Eixo pós-w1 (etapas 0–7) e pós-w2 (fecho gen4m/core/firmware/regdb):
contrato de runtime desenhado — máquina de estados da interface,
coexistência BT/Wi-Fi, suspend/resume/WoWLAN, modos/regulação e
recuperação pós-crash com log redigido. Estado atual só sem RF
(`rfkill-blocked`); scan/connect são estados de desenho, não claims.

- `manifest.json` — desenho honesto: só G0 passa (fecho w2
  `blocked-core`, coexistência/power/regulatório/recovery unknown);
  `hw_percent=0`.
- `matriz.json` — gates G0–G5, estados, 21 transições, interfaces.
- `check_wifi3.py` — checker fail-closed (stdlib).
- `gen_fixtures.py` — gera manifest/matriz/fixtures deterministicamente.
- `fixtures/` — geradas pelo script (2 PASS, resto FAIL, um por regra).

```sh
python3 lab/swarm/w3-73-wifi3/check_wifi3.py
python3 lab/swarm/w3-73-wifi3/check_wifi3.py --fixtures
python3 -m unittest tests.test_swarm_w3_73_wifi3
```
