# w15-73-pagemigration15 — desenho de presença page migration (offline)

NAO-FLASHABLE, `NO_GO_PAGEMIGRATION15`, `prova_hw=0`,
`authorizes_flash/probe/write=false`. Eixo: primitivo core de
migração de páginas/folios (`migrate_pages`, `folio_migrate_mapping`,
`unmap_and_move`, syscall `move_pages`, `migrate_misplaced_folio`,
`migrate_vma`, isolamento, ZONE_MOVABLE, THP, CMA, hotremove,
balloon) — distinto de compaction15 (desfragmentação) e
numabalancing15 (política autonuma). Presença no rodin é `null` em
todos os 12 mecanismos, config é `null`, nenhuma migração alegada,
nenhuma taxa/latência.

- `pagemigration15_modelo.py` — matriz, configs, proibições.
- `pagemigration15_checker.py` — checker fail-closed multi-doc.
- `matriz-presenca.json`, `configs.json`, `proibicoes.json`.
- `fixtures/` — 29 mutações adversariais, todas devem FAIL.

```bash
python3 -B lab/swarm/w15-73-pagemigration15/pagemigration15_checker.py
python3 -B -m unittest tests/test_swarm_w15_73_pagemigration15.py -v
```
