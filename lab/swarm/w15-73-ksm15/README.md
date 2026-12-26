# w15-73-ksm15 — KSM desenho, presenca null, sem merge alegado (offline)

NAO-FLASHABLE, `NO_GO_KSM15`, `prova_hw=0`,
`authorizes_flash/probe/write=false`. Matriz KSM (core, opt-in
mergeable, zero pages, advisor, merge entre nos) e desenho de ciclo
— **presenca null, nenhum merge alegado** (config, parametros,
contadores, economia e custo todos `null`; `run` nao habilitado).

- `ksm15_modelo.py` — constantes e `pode_habilitar_merge` fail-closed.
- `ksm15_checker.py` — checker fail-closed multi-doc.
- `matriz.json`, `desenho-merge.json`, `parametros.json`,
  `proibicoes.json` — documentos validados em conjunto.
- `fixtures/` — mutacoes adversariais, todas devem FAIL.

```bash
python3 -B lab/swarm/w15-73-ksm15/ksm15_checker.py
python3 -B -m unittest tests/test_swarm_w15_73_ksm15.py -v
```
