# w16-73-rcu16 — RCU desenho, presenca null (offline)

NAO-FLASHABLE, `NO_GO_RCU16`, `prova_hw=0`,
`authorizes_flash/probe/write=false`. Eixo novo (sem lane RCU
anterior na 7.3): matriz tree/SRCU/tasks/tasks-trace/expedited/
nocb/stall-detector e desenho de ciclo de grace period —
**presenca null, nenhum grace period medido alegado** (config,
flavor, callbacks, CPUs, latencia, timeout, expedited e nocb
todos `null`; nocb e stall detector nao sao flavors de grace
period).

- `rcu16_modelo.py` — constantes e `pode_medir_grace_period`/
  `pode_liberar_apos_grace_period` fail-closed.
- `rcu16_checker.py` — checker fail-closed multi-doc.
- `matriz.json`, `desenho.json`, `limites.json`, `proibicoes.json` —
  documentos validados em conjunto.
- `fixtures/` — mutacoes adversariais, todas devem FAIL.

```bash
python3 -B lab/swarm/w16-73-rcu16/rcu16_checker.py
python3 -B -m unittest tests/test_swarm_w16_73_rcu16.py -v
```
