# w4-73-wifi4 — segurança/roaming Wi-Fi p/ kernel 7.3 (rodin)

**NAO-FLASHABLE, HW0/offline.** Owns: `lab/swarm/w4-73-wifi4/**`,
`docs/swarm/w4-73-wifi4.md`, `tests/test_swarm_w4_73_wifi4.py`.

Eixo pós-w1 (etapas 0–7), pós-w2 (fecho gen4m/core/firmware/regdb) e
pós-w3 (runtime/coexistência/power/recovery): contrato de segurança e
mobilidade desenhado — autenticação/PMF, credenciais/supplicant,
roaming 802.11r/k/v, banda/PHY/largura/DFS e privacidade de scan.
Nenhum scan/connect/roam/uso de credencial foi executado; 6 GHz, HE/EHT
e larguras nascem `unknown`, não claim de capacidade.

- `manifest.json` — desenho honesto: só G0 passa (pré-requisito w3
  `blocked-runtime`, PMF/supplicant/roaming/banda/scan unknown);
  legado open/WEP/TKIP proibido por desenho; `hw_percent=0`.
- `matriz.json` — gates G0–G5, modos, bandas/PHY, invariantes.
- `check_wifi4.py` — checker fail-closed (stdlib).
- `gen_fixtures.py` — gera manifest/matriz/fixtures deterministicamente.
- `fixtures/` — geradas pelo script (2 PASS, resto FAIL, um por regra).

```sh
python3 lab/swarm/w4-73-wifi4/check_wifi4.py
python3 lab/swarm/w4-73-wifi4/check_wifi4.py --fixtures
python3 -m unittest tests.test_swarm_w4_73_wifi4
```
