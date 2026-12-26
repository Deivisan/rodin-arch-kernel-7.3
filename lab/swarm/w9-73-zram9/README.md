# w9-73-zram9 — dimensionamento zram/algoritmo (offline)

NAO-FLASHABLE, `NO_GO_ZRAM9`, `prova_hw=0`,
`authorizes_flash/probe/write=false`. Eixo novo (sem lane zram/swap
anterior na 7.3): cenários de dimensionamento como intervalos de
fração sobre base abstrata de 100 unidades — nenhum tamanho afirmado
para o rodin — e algoritmos de compressão como taxonomia genérica
com ratio hipotético, nenhum selecionado/provado. Writeback/
backing_dev proibidos sem prova.

- `zram9_modelo.py` — constantes e aritmética de intervalos.
- `zram9_checker.py` — checker fail-closed multi-doc.
- `modelo-dimensionamento.json`, `algoritmos.json`,
  `proibicoes.json` — documentos validados em conjunto.
- `fixtures/` — 31 mutações adversariais, todas devem FAIL.

```bash
python3 -B lab/swarm/w9-73-zram9/zram9_checker.py
python3 -B -m unittest tests/test_swarm_w9_73_zram9.py -v
```
