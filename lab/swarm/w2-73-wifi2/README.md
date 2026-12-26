# w2-73-wifi2 — closure Wi-Fi gen4m p/ kernel 7.3 (rodin)

**NAO-FLASHABLE, HW0/offline.** Owns: `lab/swarm/w2-73-wifi2/**`,
`docs/swarm/w2-73-wifi2.md`, `tests/test_swarm_w2_73_wifi2.py`.

Aprofunda a `w1-73-wifi` (etapas 0–7) no fecho concreto do
`wlan_drv_gen4m_6899`: core cfg80211/mac80211/rfkill/libarc4
empacotado, configs OS3 pinadas por tamanho, `regulatory.db` assinado
e ordem topológica de carga. Fatos do inventário 6.6.166 (bloco K/T);
não provam o 7.3.

- `manifest.json` — desenho honesto: só G0 passa (core `m-unpackaged`,
  sha das configs pendente, regdb ausente); `hw_percent=0`.
- `matriz.json` — gates G0–G5, precedências, variantes proibidas, pins.
- `check_wifi2.py` — checker fail-closed (stdlib).
- `gen_fixtures.py` — gera manifest/matriz/fixtures deterministicamente.
- `fixtures/` — 47 fixtures (2 PASS, 45 FAIL).

```sh
python3 lab/swarm/w2-73-wifi2/check_wifi2.py
python3 lab/swarm/w2-73-wifi2/check_wifi2.py --fixtures
python3 -m unittest tests.test_swarm_w2_73_wifi2
```
