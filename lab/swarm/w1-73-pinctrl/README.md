# w1-73-pinctrl — estados pinctrl × config elétrica (7.3)

NAO-FLASHABLE, HW0, `authorizes=false`. PASS = forma apenas.

- `matrix.json` — cubo config 704 + cubo transição 352, allowed=0
- `fixtures.json` — 36 fixtures (1 PASS + 35 FAIL fail-closed)
- `check_pinctrl.py --fixtures` — recomputa célula a célula
- `gen_matrix.py` — regenera matrix/fixtures (determinístico)

Doc: `docs/swarm/w1-73-pinctrl.md` · Teste:
`tests/test_swarm_w1_73_pinctrl.py`
