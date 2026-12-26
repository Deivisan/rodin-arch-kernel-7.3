# w2-73-dt2 — segunda ordem DT mt6899 (rodin, kernel 7.3)

**NAO-FLASHABLE, HW=0.** Não repete a matriz 22×8 da w1-73-dt: deriva
dos mesmos fatos do `mt6899-rodin-stage3.dts` o fecho de dependências
conhecidas, a ordem topológica, a impossibilidade de enable dos 13 nós
disabled/absent (52 bloqueios) e a geometria de `reg`/IRQ. Cenários
hipotéticos provam que seguem bloqueados; `enableable=false`,
`authorizes=false`, `plan_current=[]`, gates todos fechados.

- `checker.py` — fatos + derivações + validação fail-closed (recomputa
  fecho, consumidores, ciclos, topo, bloqueios, cenários e geometria;
  qualquer divergência recusa). rc 0/1/2.
- `design.json` — derivado congelado (`checker.expected_design()`).
- `fixtures.json` — 34 fixtures negativas (≥12), todas recusadas.

```sh
python3 checker.py design.json --fixtures fixtures.json
python3 -m unittest tests.test_swarm_w2_73_dt2  # da raiz da tree
```

Detalhe em `docs/swarm/w2-73-dt2.md`.
