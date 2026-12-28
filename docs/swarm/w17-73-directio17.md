# w17-73-directio17 — direct IO (desenho) — kernel 7.3 rodin MT6899

> **Registro histórico (superseded):** o placar citado neste arquivo, 54/190 stale, é da época da lane; o vigente é **85,26% @04c4667 (162/190 @04c4667)**, teto 88,95% @04c4667, HW=0 — ver `docs/GATES-E-PLACAR.md`.

Status: **NAO-FLASHABLE**, HW=0, authorizes=false. Staging apenas; sem
push/flash/reboot/UFS-write. Placar 7.3 pinado 54/190 offline (contexto
da tarefa, não medido nesta lane).

## Escopo / eixo
Desenho de direct IO: abertura com `O_DIRECT`, alinhamento de
buffer/offset/tamanho, bypass de page cache, caminho iomap/dio,
fallback para buffered, lock de inode/truncamento concorrente —
presença null, **nenhum I/O alegado**. Fora de escopo, não duplicado:
block I/O genérico/escalonador/blk-mq é a lane `w16-73-io16` e
io_uring é a lane `w14-73-iouring14` (checker reprova contrabando de
SQPOLL/fixed buffers/ring e de escalonador ativo). Nenhuma alegação
de O_DIRECT suportado, arquivo aberto, flag aplicada, alinhamento
validado, fallback observado ou leitura/escrita direta executada.

## Desenho
- **Presença null honesto**: `o_direct_suportado`,
  `iomap_dio_presente`, `dio_generico_presente`,
  `fs_ext4_dio_suportado`, `fs_f2fs_dio_suportado`,
  `fs_erofs_dio_suportado`, `bypass_pagecache_disponivel`,
  `fallback_buffered_disponivel`, `dio_lock_suportado`,
  `dma_alinhamento_conhecido` são `None` explícito. `True` alegaria
  presença sem evidência; `False` alegaria ausência sem evidência —
  ambos reprovam. Ausência do campo também reprova.
- **Abertura só desenho**: modelo `design-only-o-direct`;
  `arquivo_aberto/flag_aplicada/aplicado/medido` false exato.
- **Alinhamento só desenho**: `design-only-alinhamento-dio` (nenhum
  buffer alocado, nada validado).
- **Caminho dio só desenho**: `design-only-iomap-dio` (nada submetido,
  fallback não observado).
- **Sem I/O por construção**: modelo `design-only-sem-io`;
  `leitura_direta_executada/escrita_direta_executada/
  dispositivo_aberto/aplicado/medido` false, `operacoes_io=[]`,
  `submissoes=[]`, `acoes_agora=[]`.
- **Números null**: alinhamentos de buffer/offset/tamanho, tamanho de
  bloco lógico, tamanho mínimo de dio, dma_alignment, latência,
  throughput e iops são `None` — número preenchido reprova como
  inventado.
- **Componentes**: presenca-direct-io (bloqueado sem confirmação),
  abertura-o-direct, alinhamento-dio, caminho-iomap-dio,
  fallback-buffered, concorrencia-lock-dio, operacoes-sem-io —
  desenho-não-implementado/bloqueado, com dependências e lacunas.
- **Cenários sintéticos** (rótulo `sintetico-nao-evidencia`, premissa
  de I/O executado sempre false): desconhecido → bloqueado sem
  confirmação; hipotético-ausente → bloqueado sem caminho direct-io;
  hipotético-presente → desenho possível sem I/O executado. Premissa
  hipotética nunca vira alegação de presença; conclusão promovida
  reprova.

## Módulos (`lab/swarm/w17-73-directio17/`, prefixo `directio17_`)
`directio17_model` (contexto, presença nula, números nulos,
componentes, `concluir`, `build_matrix`), `directio17_checker`
(fail-closed: vazio, string "false"/"true", bool no lugar de int,
negativo, authorizes/flashable ≠ false estrito, hw ≠ 0, presença
não-nula, abertura/alinhamento/submissão alegados, I/O alegado, token
proibido normalizado sem acento, anti-duplicação io_uring/io16),
`directio17_gen` (regenera matriz + 39 fixtures `fail-*.json`),
`directio17_matrix.json`.

## Testes
`tests/test_swarm_w17_73_directio17.py` — unittest.TestCase, 16 testes:
matriz válida/disco, null honesto, conclusões, presença presente/
ausente, abertura, alinhamento, caminho dio/fallback, sem I/O
alegado, números inventados, authorizes/hw/flashable, contexto,
promoção, contrabando/anti-duplicação, chave extra/faltante e todas
as fixtures fail.

```bash
python3 -B lab/swarm/w17-73-directio17/directio17_checker.py
python3 -B -m unittest tests/test_swarm_w17_73_directio17.py -v
```

## Limite honesto / próximo passo (fora desta lane)
Nada foi medido em hardware nem emulado: se o kernel 7.3 do rodin
expõe O_DIRECT/iomap-dio e com qual alinhamento esta lane não sabe e
não alega. Confirmar em fonte primária (defconfig/headers do 7.3)
antes de lane nova com números citados; nunca preencher null por
chute, e qualquer execução de I/O futura exige autorização explícita
fora desta lane.
