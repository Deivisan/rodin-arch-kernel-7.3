# w16-73-signal16 — sinais POSIX, desenho de entrega (offline)

NAO-FLASHABLE, `NO_GO_SIGNAL16`, `prova_hw=0`,
`authorizes_flash/probe/write=false`. Eixo novo (sem lane signal
anterior na 7.3): taxonomia de classes de sinal e desenho de entrega
com **presença `null` e entrega nunca alegada** (número, latência,
máscara inicial e limite de fila `null`; `entrega_alegada=false`).

- `signal16_modelo.py` — constantes e modelo fail-closed.
- `signal16_checker.py` — checker fail-closed multi-doc.
- `matriz-sinais.json`, `desenho-entrega.json`, `semantica.json`,
  `proibicoes.json` — documentos validados em conjunto.
- `fixtures/` — 41 mutações adversariais, todas devem FAIL.

```bash
python3 -B lab/swarm/w16-73-signal16/signal16_checker.py
python3 -B -m unittest tests/test_swarm_w16_73_signal16.py -v
```
