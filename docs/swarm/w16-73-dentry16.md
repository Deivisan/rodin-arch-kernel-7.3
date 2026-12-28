# w16-73-dentry16 — dentry/inode cache: desenho de presença, nenhum hit alegado

> **Registro histórico (superseded):** o placar citado neste arquivo, 54/190 stale, é da época da lane; o vigente é **85,26% @04c4667 (162/190 @04c4667)**, teto 88,95% @04c4667, HW=0 — ver `docs/GATES-E-PLACAR.md`.

Kernel 7.3 rodin (MT6899), base `c4193a4`, placar **54/190**.
Veredito: **BLOCKED** · **NAO-FLASHABLE** · HW=0 · `authorizes=false`.
Sem flash, sem push, sem leitura de hardware nesta lane.

## Eixo

Desenho de presença dos caches de dentry/inode em si — superfícies
(`/proc/sys/fs/dentry-state`, `inode-state`/`inode-nr` candidatos,
linhas `dentry`/`inode_cache` candidatas em `/proc/slabinfo`,
`SReclaimable` candidato em `/proc/meminfo`, `/proc/config.gz`,
símbolos candidatos), config candidata, caches candidatos (dentry
positivo, dentry negativo, inode, hashes de dentry/inode, shrinker —
todos candidatos), métricas e operações candidatas
(`lookup/d_alloc/d_add/dput/shrink_dcache/drop_caches`) — antes de
qualquer leitura de contador, lookup ou reclaim.

## Regra central: presença null, sem hit alegado

- Toda célula de presença/valor é `null`: nem existe nem não existe.
  Listar superfície, config ou cache é pergunta, não prova.
- **Nenhum hit é alegado**: `hit`, `miss`, `entradas`,
  `tamanho_cache` e `politica_shrinker` ficam `null` em todos os
  caches candidatos. Sem hit, sem miss, sem tamanho, sem shrinker.
- `medido`/`executado` são `"NAO-ALEGADO"` — nunca `true` nem
  `false`, porque offline nenhum dos dois tem fonte.
- Config candidata não afirma existência na árvore 7.3 nem valor
  `=y`/`=n`/número; cache de outro SoC/distro/Android não transfere
  ao rodin.
- Cobertura é contagem de perguntas null, não de provas; não move o
  placar 54/190.

## Artefatos (staging, owns desta lane)

- `lab/swarm/w16-73-dentry16/dentry16_matriz.py` — matriz canônica
  (superfícies, config, caches, métricas, operações, regras, riscos).
- `lab/swarm/w16-73-dentry16/dentry16_model.py` — inventário
  pinado BLOCKED a partir da matriz.
- `lab/swarm/w16-73-dentry16/dentry16_check.py` — checker
  fail-closed (stdlib, offline, somente leitura): reprova chave
  extra/ausente, tipo errado (`bool != int`, `"false" != false`),
  presença/cache/valor preenchido, número fora da allowlist
  (placar/HW/cobertura), placar/cobertura divergentes e vazamento.
- `lab/swarm/w16-73-dentry16/dentry16_gen.py` — gera
  `inventario.json` + fixtures (1 pass, demais fail, uma mutação por
  alegação proibida).
- `lab/swarm/w16-73-dentry16/fixtures/` — ≥12 fixtures.
- `tests/test_swarm_w16_73_dentry16.py` — testes só desta lane.

## Como verificar (escopo estreito, sem pyc)

```sh
python3 -B lab/swarm/w16-73-dentry16/dentry16_gen.py
python3 -B lab/swarm/w16-73-dentry16/dentry16_check.py
python3 -B -m unittest tests.test_swarm_w16_73_dentry16 -v
```

## Travamento

Flip, leitura de cache em hardware, escrita em `drop_caches` e
execução em HW exigem OK explícito do Deivison, com bloco único e
ação nomeada. Até lá: BLOCKED, NAO-FLASHABLE, HW=0,
`authorizes=false`.
