# w9-73-rng9 — HW RNG/entropy e desenho jitterentropy (offline)

NAO-FLASHABLE, `NO_GO_RNG9`, `prova_hw=0`,
`authorizes_flash/probe/write=false`. Eixo novo (sem lane rng/crypto
anterior na 7.3): taxonomia de fontes de entropia e desenho de
jitterentropy com testes de saúde — **qualidade nunca alegada**
(bits/byte e min-entropy `null`, presença de TRNG no rodin `null`,
crédito de entropia 0 sem validação).

- `rng9_modelo.py` — constantes e crédito fail-closed.
- `rng9_checker.py` — checker fail-closed multi-doc.
- `fontes.json`, `desenho-jitterentropy.json`, `testes-saude.json`,
  `proibicoes.json` — documentos validados em conjunto.
- `fixtures/` — 41 mutações adversariais, todas devem FAIL.

```bash
python3 -B lab/swarm/w9-73-rng9/rng9_checker.py
python3 -B -m unittest tests/test_swarm_w9_73_rng9.py -v
```
