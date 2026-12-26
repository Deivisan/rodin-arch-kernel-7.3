# w15-73-thp15 — desenho THP, presença null (offline)

NAO-FLASHABLE, `NO_GO_THP15`, `prova_hw=0`,
`authorizes_flash/probe/write=false`. Eixo novo (sem lane THP/
hugepage anterior na 7.3): matriz genérica de desenho THP
(enabled/defrag/shmem/khugepaged/madvise/use_zero_page) com
presença `null` em tudo — nenhuma hugepage, modo, tamanho, contagem
ou presença/ausência é alegada para o rodin, e nenhuma opção é
selecionada, recomendada ou aplicada.

- `thp15_modelo.py` — constantes e aritmética de ordem abstrata.
- `thp15_checker.py` — checker fail-closed multi-doc.
- `desenho.json`, `presenca.json`, `proibicoes.json` — documentos
  validados em conjunto.
- `fixtures/` — 40 mutações adversariais, todas devem FAIL.

```bash
python3 -B lab/swarm/w15-73-thp15/thp15_checker.py
python3 -B -m unittest tests/test_swarm_w15_73_thp15.py -v
```
