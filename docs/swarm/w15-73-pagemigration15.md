# Swarm w15-73-pagemigration15 — desenho de presença page migration 7.3 (offline)

NAO-FLASHABLE. Veredito: `NO_GO_PAGEMIGRATION15`,
`authorizes_flash=false`, `authorizes_probe=false`,
`authorizes_write=false`, `flashable=false`, `prova_hw=0` em docs,
fixtures, checker e testes. Nenhum hardware tocado, nenhum
flash/reboot, nenhuma escrita em UFS/GPT/partição, nenhum push
nesta lane (staging local).

## Eixo
O primitivo core de **migração de páginas/folios em si** — mover a
página — distinto das lanes irmãs w15-73-compaction15
(desfragmentação, que usa migração como ferramenta) e
w15-73-numabalancing15 (política autonuma, que decide quando
migrar). Aqui é só **desenho de presença**: cada mecanismo tem
`presenca_rodin=null` (desconhecida, nem presente nem ausente),
`config_rodin=null`, `migrado_rodin=false`, `exercitado=false`,
`taxa_sucesso_rodin=null`, `latencia_rodin=null`, e
`migracao_alegada=false` / `presenca_afirmada=false` em todos os
docs. Desenhar a matriz não prova presença nem autoriza migrar.

## O que entrega
1. **Matriz** (`matriz-presenca.json`): 12 mecanismos por camada —
   core (`migrate_pages_core`, `folio_migrate_mapping`,
   `unmap_and_move`, `migrate_misplaced_folio`,
   `thp_folio_migration`), syscall (`move_pages_syscall`),
   isolamento (`page_isolation`), alocação (`movable_zone_alloc`),
   consumidores (`migrate_vma`, `cma_migration_consumer`,
   `memory_hotremove_migration`, `balloon_migration`) — todos com
   presença/config/métrica `null`.
2. **Configs** (`configs.json`): 10 configs genéricos relacionados
   (`CONFIG_MIGRATION`, `CONFIG_COMPACTION`, `CONFIG_NUMA`,
   `CONFIG_MEMORY_HOTREMOVE`, `CONFIG_CMA`,
   `CONFIG_TRANSPARENT_HUGEPAGE`, `CONFIG_HMM_MIRROR`,
   `CONFIG_MMU_NOTIFIER`, `CONFIG_ZONE_DEVICE`,
   `CONFIG_MEMORY_BALLOON`), `valor_rodin=null`, `afirmado=false`.
3. **Proibições** (`proibicoes.json`): 12 bloqueadas — migrar
   página, `move_pages`, `migrate_vma`, isolar página, hotremove,
   CMA alloc, balloon inflate, afirmar presença sem fonte, afirmar
   config sem defconfig, afirmar taxa/latência, escrever
   `/proc/sys/vm`, flash/reboot sem OK.

## Checker e testes
Módulos únicos prefixados `pagemigration15_`
(`pagemigration15_modelo.py`, `pagemigration15_checker.py`).
Checker fail-closed multi-doc: chaves exatas, bools estritos
(`0`/`"false"` não passam; `prova_hw=false` não é `0`),
ordem/conjunto exatos de mecanismos/configs/proibições, presença
`false` também rejeitada (ausência afirmada sem fonte é alegação),
cross-checks (matriz exige proibição de migrar/`move_pages`/
`migrate_vma`/presença; configs exigem proibição de afirmar
config) e anti-contrabando em texto livre. Saída sempre
`authorizes_*=false`, `migracao_alegada=false`,
`page_migration_rodin_proven=false`; rc 0=PASS_NO_GO, 1=FAIL,
2=erro. 29 fixtures negativas em `fixtures/`, todas FAIL com o
código esperado.

```bash
python3 -B lab/swarm/w15-73-pagemigration15/pagemigration15_checker.py
python3 -B -m unittest tests/test_swarm_w15_73_pagemigration15.py -v
```

## Próximos passos (fora desta lane)
Só com fonte (defconfig/DT do aparelho) algum mecanismo sai de
`null` para presença afirmada, e só com log em janela autorizada
alguma migração pode ser alegada — com revisão independente.
Executar qualquer ação proibida exige autorização explícita do
Deivison.
