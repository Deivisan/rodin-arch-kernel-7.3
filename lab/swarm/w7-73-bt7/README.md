# w7-73-bt7 — identidade BD_ADDR / privacidade BT (7.3, HW0)

NAO-FLASHABLE, `authorizes=false`, placar HW 0%. Eixo: estado do
BD_ADDR (placeholder/provisionado redigido/random static), RPA/IRK e
persistência para bonding — distinto do transporte da `w1-73-bt`.
Referência: hci0 BT 5.3 no 6.6, não transferível ao 7.3.

- `bt7_checker.py` — checker fail-closed (PASS=0, DEFER=3, BLOCK=2)
- `bt7_gen_fixtures.py` — gera `matriz.json`, `fixtures.json`,
  `evidence.example.json` deterministicamente
- Doc: `docs/swarm/w7-73-bt7.md`; testes:
  `tests/test_swarm_w7_73_bt7.py`

Uso: `python3 bt7_checker.py evidence.example.json` ou
`python3 bt7_checker.py --fixtures fixtures.json --log`.
