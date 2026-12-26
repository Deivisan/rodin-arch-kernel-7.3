# w4-73-dt4 — quarta ordem DT mt6899 (rodin, kernel 7.3)

**NAO-FLASHABLE, HW=0.** Não repete a matriz 22×8 da w1-73-dt, o
fecho/geometria da w2-73-dt2 nem a mutação única da w3-73-dt3: deriva
dos mesmos fatos do `mt6899-rodin-stage3.dts` a combinatória de
conjuntos de correções hipotéticas — combinações k=2..6 dos 44 fixes
(k=2: 0/946 desbloqueiam no modelo; k=3: 10/13244), pares exatamente
aditivos (sinergia 0 nos 946 pares), categorias em pares (nunca
desbloqueiam) e trios (só 2 de 20, no modelo), limiares de cobertura
(50% dos bloqueios ≥18 fixes), custo mínimo por t nós (3t até 10,
depois 34/38/44) e ordem/garantia (32 fixes podem não desbloquear
nada; 33º força o primeiro no modelo; 933120 conjuntos retidos
mínimos). `enableable=false`, `authorizes=false`, `plan_current=[]`,
gates todos fechados; desbloquear no modelo não autoriza nada.

- `dt4_checker.py` — fatos + derivações + validação fail-closed (recomputa
  combinações por inclusão-exclusão, pares, categorias, cobertura, nós
  e garantia por DP; qualquer divergência recusa). rc 0/1/2.
- `design.json` — derivado congelado (`checker.expected_design()`).
- `fixtures.json` — 51 fixtures negativas (≥12), todas recusadas.

```sh
python3 dt4_checker.py design.json --fixtures fixtures.json
python3 -m unittest tests.test_swarm_w4_73_dt4  # da raiz da tree
```

Detalhe em `docs/swarm/w4-73-dt4.md`.
