# w15-73-damon15 — DAMON/DAMOS desenho, presenca null (offline)

NAO-FLASHABLE, `NO_GO_DAMON15`, `prova_hw=0`,
`authorizes_flash/probe/write=false`. Eixo novo (sem lane DAMON
anterior na 7.3): matriz core/vaddr/paddr/sysfs/DAMOS/reclaim/
lru_sort e desenho de ciclo de monitoramento — **presenca null,
nenhum monitoramento alegado** (config, contextos, regioes, alvo,
intervalos, quota e acao padrao todos `null`; acao sobre paginas e
desenho so de DAMOS/reclaim/lru_sort, nunca do core).

- `damon15_modelo.py` — constantes e `pode_monitorar`/
  `pode_aplicar_acao` fail-closed.
- `damon15_checker.py` — checker fail-closed multi-doc.
- `matriz.json`, `desenho.json`, `limites.json`, `proibicoes.json` —
  documentos validados em conjunto.
- `fixtures/` — mutacoes adversariais, todas devem FAIL.

```bash
python3 -B lab/swarm/w15-73-damon15/damon15_checker.py
python3 -B -m unittest tests/test_swarm_w15_73_damon15.py -v
```
