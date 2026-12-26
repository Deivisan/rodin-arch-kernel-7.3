# w16-73-pagecache16 — page cache desenho: presença null, sem hit/writeback

Kernel 7.3, rodin/MT6899. **NAO-FLASHABLE**, veredito
`NO_GO_PAGECACHE16`, `prova_hw=0`, `authorizes=false` (flash/probe/
write também `false`). Lane offline de desenho; nada aqui autoriza
flash, probe, escrita em sysctl, `drop_caches`, sync forçado, reboot
ou medição no aparelho.

## Eixo

- **Presença `null` honesto**: sem prova em hardware, o page cache
  no rodin não se afirma presente **nem ausente** —
  `presente_rodin`, os sysctls `vm.dirty_*`, `proc_vmstat` e
  `meminfo_cached` são `null` no desenho e em toda linha da matriz,
  e `presenca_alegada=false`. `true`, `false`, `"y"` e `1` reprovam
  igual: afirmam mais do que o desenho sabe.
- **Sem hit alegado**: nenhum contador de acerto de aparelho entra
  como número. `hit_alegado=false`, `hit_executado_hw=false` e
  `taxa_hit_cache`, `hits_cache`, `misses_cache`, `paginas_cache`,
  `readahead_paginas` e `latencia_leitura_cache_ns` sempre `null` —
  nem zero, porque zero também é medição alegada.
- **Sem writeback alegado**: `writeback_alegado=false`,
  `writeback_executado_hw=false` e `paginas_sujas`,
  `paginas_writeback` e `bytes_writeback` sempre `null`.
  Contrabando em notas ("hit rate", "writeback medido", `nr_dirty`,
  `pgpgout`, `vm.dirty_ratio`, vmstat/meminfo colado, percentual ou
  número de páginas) reprova igual.
- **Matriz eixo×alvo**: eixos (presença null, hit não alegado,
  writeback não alegado, autorização falsa, `prova_hw` zero,
  veredito NO_GO, tipo estrito, notas sem contrabando, proibições
  intactas) × alvos de desenho (folios/xarray, readahead, writeback
  de páginas sujas, `/proc/vmstat`, sysctls `vm.dirty_*`, Cached do
  meminfo). É desenho do que seria conferido: `metrica=null`,
  `resultado_hw=null`, `provado_rodin=false` — desenho offline não
  vira prova de hardware nem promove veredito.

## Fail-closed

Checker multi-doc (`pagecache16_checker.py`) sobre os JSON gerados
por `pagecache16_gen.py` a partir de `pagecache16_modelo.py`.
Reprova: vazio, `"false"` como string, bool-como-int, negativo,
`authorizes!=false`, `prova_hw!=0`, presença afirmada (true ou
false), sysctl/vmstat/métrica não-`null` (zero incluso), resultado
HW inventado, hit/writeback HW alegado, regra/proibição removida,
campo extra/ausente e contrabando em notas. 39 fixtures negativas
em `fixtures/`, todas FAIL com código esperado.

## Como rodar

```bash
python3 -B lab/swarm/w16-73-pagecache16/pagecache16_gen.py --check
python3 -B lab/swarm/w16-73-pagecache16/pagecache16_checker.py
python3 -B -m unittest tests/test_swarm_w16_73_pagecache16.py -v
```

PASS aqui significa apenas desenho coerente e ainda NO_GO — não é
prova de presença, de ausência, de hit, de writeback ou de
funcionamento do page cache no rodin.
