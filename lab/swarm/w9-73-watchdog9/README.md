# w9-73-watchdog9 — WDT implícito / nowayout (offline)

NAO-FLASHABLE, `NO_GO_WATCHDOG9`, `prova_hw=0`, `authorizes=false`,
`wdt_armado=false`. Eixo novo (sem lane watchdog/WDT anterior na
7.3): nó `watchdog` implícito sem `status="disabled"` e clocks
desconhecidos = risco alto, nunca seguro; timeout/pretimeout/
nowayout `null`; desenho de estados/transições não executável com
nowayout decidido antes de armar; **nunca armar** nesta lane.

- `watchdog9_modelo.py` — riscos, estados, transições, gates,
  `risco_implicito`/`relacao_timeout`/`transicao_desenho`/`pode_armar`.
- `watchdog9_checker.py` — checker fail-closed multi-doc.
- `estado-implicito.json`, `desenho-nowayout.json`,
  `proibicoes.json` — documentos validados em conjunto.
- `fixtures/` — 33 mutações adversariais, todas devem FAIL.

```bash
python3 -B lab/swarm/w9-73-watchdog9/watchdog9_checker.py
python3 -B -m unittest tests/test_swarm_w9_73_watchdog9.py -v
```
