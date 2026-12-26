# w1-73-wifi — port Wi-Fi/BT p/ kernel 7.3 (rodin)

**NAO-FLASHABLE, HW0/offline.** Owns: `lab/swarm/w1-73-wifi/**`,
`docs/swarm/w1-73-wifi.md`, `tests/test_swarm_w1_73_wifi.py`.

- `matriz.json` — etapas 0–7 (inventário → carga/coexistência), gate e
  evidência de cada uma, estado honesto de hoje.
- `modelo.json` — manifesto atual: etapa 0 bloqueada (chip/fonte
  desconhecidos nesta lane; 7.3 sem driver consys).
- `w1_73_wifi_checker.py` — checker fail-closed do manifesto
  (monotônico, privacidade, anti bool/string/NaN).
- `fixtures.json` — 21 fixtures (2 PASS sintéticos, 19 negativos).

```sh
python3 lab/swarm/w1-73-wifi/w1_73_wifi_checker.py
python3 -m unittest tests.test_swarm_w1_73_wifi
```
