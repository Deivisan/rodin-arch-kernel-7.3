# w3-73-dt3 — terceira ordem DT mt6899 (rodin, kernel 7.3)

**NAO-FLASHABLE, HW=0.** Não repete a matriz 22×8 da w1-73-dt nem o
fecho/geometria da w2-73-dt2: deriva dos mesmos fatos do
`mt6899-rodin-stage3.dts` a sensibilidade do bloqueio — 65 flips de
mutação única (nenhum desbloqueia, residual mínimo 2, flip de status com
ganho 0), distância mínima 3–14 por nó, 44 fixes distintos para os 52
bloqueios, alavancagem máxima 2 (sem fix mágico), redundância por
categoria, 11 classes de equivalência, janelas de endereço e 12
inferências proibidas com testemunhas. `enableable=false`,
`authorizes=false`, `plan_current=[]`, gates todos fechados; zerar os
bloqueios no modelo não autoriza nada.

- `checker.py` — fatos + derivações + validação fail-closed (recomputa
  flips, distância, k-flips, redundância, gargalos, classes, janelas e
  inferências; qualquer divergência recusa). rc 0/1/2.
- `design.json` — derivado congelado (`checker.expected_design()`).
- `fixtures.json` — 48 fixtures negativas (≥12), todas recusadas.

```sh
python3 checker.py design.json --fixtures fixtures.json
python3 -m unittest tests.test_swarm_w3_73_dt3  # da raiz da tree
```

Detalhe em `docs/swarm/w3-73-dt3.md`.
