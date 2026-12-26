# Swarm w9-73-zram9 — dimensionamento zram/algoritmo 7.3 (offline)

NAO-FLASHABLE. Veredito: `NO_GO_ZRAM9`, `authorizes_flash=false`,
`authorizes_probe=false`, `authorizes_write=false`, `flashable=false`,
`prova_hw=0` em docs, fixtures, checker e testes. Nenhum hardware
tocado, nenhum flash/reboot, nenhuma escrita em UFS/GPT/partição,
nenhum push nesta lane (staging local).

## Eixo novo
Não há lane anterior de zram/swap na 7.3 (`docs/swarm/*zram*` e
`*swap*` vazios; só uma fixture de outra lane menciona swap). Esta
lane modela **dimensionamento e escolha de algoritmo de compressão
como modelo offline com intervalos**: cenários são frações de uma
base abstrata de 100 unidades (nunca GiB, nunca tamanho afirmado
para o rodin/MT6899), e algoritmos são taxonomia genérica com razão
de compressão hipotética em intervalo. Modelar ≠ recomendar ≠
aplicar: nenhum cenário é recomendado/aplicado, nenhum algoritmo é
selecionado/provado, disponibilidade no kernel do aparelho é
desconhecida (`null`), benchmark do aparelho é `null`.

## O que entrega
1. **Modelo** (`modelo-dimensionamento.json`): 4 cenários —
   conservador [0,125–0,25], moderado [0,25–0,5], agressivo
   [0,5–0,75], extremo_modelado [0,75–1,0] da base abstrata, com
   resultante aritmética em unidades abstratas conferida pelo
   checker. `ram_aparelho_afirmada=null`, `disksize_rodin=null`,
   `tamanho_afirmado_rodin=false` em todos os docs.
2. **Algoritmos** (`algoritmos.json`): lzo-rle, lz4, lz4hc, zstd,
   842 com `ratio_min/max` hipotéticos e custo de CPU ordinal
   genérico; `algoritmo_selecionado=null`,
   `comp_algorithm_atual_rodin=null`, todos `selecionado=false`,
   `provado_rodin=false`, `benchmark_rodin=null`.
3. **Proibições** (`proibicoes.json`): 12 bloqueadas — **writeback
   e backing_dev proibidos sem prova** (à frente: `WRITEBACK_SEM_PROVA`,
   `BACKING_DEV_SEM_PROVA`, `IDLE_WRITEBACK_SEM_PROVA`,
   `writeback_permitido=false`, `backing_dev=null`), disksize
   afirmado, aplicar cenário, set comp_algorithm, mkswap/swapon,
   zramctl, escrever sysfs, recompress, prioridade swap afirmada,
   benchmark inventado como prova.

## Checker e testes
Módulos únicos prefixados `zram9_` (`zram9_modelo.py`,
`zram9_checker.py`). Checker fail-closed multi-doc: chaves exatas,
bools estritos (`0`/`"false"` não passam; `prova_hw=false` não é
`0`), ordem/conjunto exatos de cenários/algoritmos/proibições,
intervalos válidos (fração em (0,1], ratio >1), resultante =
fração×base conferida, cross-checks (writeback proibido exige
proibição; cenários exigem proibição de disksize; algoritmos exigem
proibição de set comp_algorithm; backing_dev nulo exige proibição)
e anti-contrabando em texto livre (tamanho em GiB, comandos de
ativação). Saída sempre `authorizes_*=false`,
`zram_rodin_proven=false`, `writeback_permitido=false`;
rc 0=PASS_NO_GO, 1=FAIL, 2=erro. 31 fixtures negativas em
`fixtures/`, todas FAIL com o código esperado.

```bash
python3 -B lab/swarm/w9-73-zram9/zram9_checker.py
python3 -B -m unittest tests/test_swarm_w9_73_zram9.py -v
```

## Próximos passos (fora desta lane)
Só com fonte (defconfig/DT do aparelho) + log de probe em janela
autorizada algum tamanho/algoritmo pode sair de intervalo hipotético
para fato do rodin, com revisão independente. Writeback continua
proibido até prova específica de backing_dev seguro. Executar
qualquer ação proibida exige autorização explícita do Deivison.
