# Swarm w15-73-hugetlb15 — hugetlb desenho/presença 7.3 (offline)

NAO-FLASHABLE. Veredito: `NO_GO_HUGETLB15`, `authorizes_flash=false`,
`authorizes_probe=false`, `authorizes_write=false`, `flashable=false`,
`prova_hw=0` em docs, fixtures, checker e testes. Nenhum hardware
tocado, nenhum flash/reboot, nenhuma escrita em UFS/GPT/partição,
nenhum push nesta lane (staging local).

## Eixo novo
Não há lane anterior de hugetlb/hugepages na 7.3 (`docs/swarm/*hugetlb*`
e `lab/swarm/*hugetlb*` vazios na base `d3b5986`). Esta lane modela
**hugetlb só como desenho: matriz de perguntas com presença `null`** —
config, suporte de arquitetura, tamanhos suportados, pool, montagem,
alocação, cgroup, contiguidade, NUMA e benefício são todos
desconhecidos (`null`), sem fonte nem evidência inventadas. **Nenhuma
página é alegada**: `pagina_alegada=false`, `tamanho_pagina_rodin=null`,
`tamanhos_suportados_rodin=null`, `nr_hugepages_rodin=null` e, em cada
linha, `tamanho_pagina=null`/`quantidade_paginas=null`. Presença
`false` também reprova: afirmar ausência sem fonte é tão indevido
quanto afirmar presença. THP é eixo distinto (`thp_distinto`), nunca
substituto de hugetlb.

## O que entrega
1. **Matriz** (`matriz-presenca.json`): 15 linhas (config_hugetlb_page,
   config_hugetlbfs, suporte_arch, tamanhos_pagina_suportados,
   pool_nr_hugepages, pool_livre_reservado, surplus_overcommit,
   hugetlbfs_montado, mmap_map_hugetlb, shm_hugetlb, cgroup_hugetlb,
   thp_distinto, contiguidade_fragmentacao, numa_pool,
   beneficio_perf), todas `presenca_rodin=null`, `evidencia=null`,
   `fonte=null`, `provado_rodin=false`.
2. **Interfaces** (`interfaces-desenho.json`): 8 interfaces genéricas
   (proc/sys/vm, sysfs/mm, hugetlbfs, MAP_HUGETLB, SHM_HUGETLB, cgroup,
   boot param, libhugetlbfs) como taxonomia; `presenca_rodin=null`,
   `caminho_observado_rodin=null`, `leitura_feita=false`,
   `escrita_permitida=false`, `interface_selecionada=null`,
   `montagem_rodin=null`.
3. **Proibições** (`proibicoes.json`): 14 bloqueadas — afirmar
   presença/tamanho/quantidade sem prova, reservar pool, escrever
   nr_hugepages, montar hugetlbfs, boot param hugepagesz, confundir
   THP com hugetlb, mmap/shm/cgroup sem prova, aplicar pool, ler
   sysfs sem autorização, benchmark inventado; `pool_rodin=null`.

## Checker e testes
Módulos únicos prefixados `hugetlb15_` (`hugetlb15_modelo.py`,
`hugetlb15_checker.py`). Checker fail-closed multi-doc: chaves exatas,
bools estritos (`0`/`"false"` não passam; `prova_hw=false` não é `0`),
ordem/conjunto exatos de matriz/interfaces/proibições, presença só
válida como `null` exato, cross-checks (matriz exige proibição de
afirmar presença; tamanho nulo exige proibição de afirmar tamanho;
nr_hugepages nulo exige proibição de escrita; interfaces exigem
proibição de mount; linha THP exige proibição de confundir) e
anti-contrabando em texto livre (tamanho de página afirmado, comandos
de mount/reserva). Saída sempre `authorizes_*=false`,
`hugetlb_rodin_proven=false`, `pagina_alegada=false`;
rc 0=PASS_NO_GO, 1=FAIL, 2=erro. 26 fixtures negativas em
`fixtures/`, todas FAIL com o código esperado.

```bash
python3 -B lab/swarm/w15-73-hugetlb15/hugetlb15_checker.py
python3 -B -m unittest tests/test_swarm_w15_73_hugetlb15.py -v
```

## Próximos passos (fora desta lane)
Só com fonte primária (defconfig/headers do aparelho) e, depois, log
de probe em janela autorizada algum item pode sair de `null` para
fato do rodin, com revisão independente. Reservar pool, montar
hugetlbfs ou passar boot param continua proibido até prova específica
e autorização explícita do Deivison.
