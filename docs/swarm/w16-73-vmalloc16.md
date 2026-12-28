# w16-73-vmalloc16 — vmalloc: desenho de presença, nenhuma área alegada

> **Registro histórico (superseded):** o placar citado neste arquivo, 54/190 stale, é da época da lane; o vigente é **85,26% @04c4667 (162/190 @04c4667)**, teto 88,95% @04c4667, HW=0 — ver `docs/GATES-E-PLACAR.md`.

Kernel 7.3 rodin (MT6899), base `4a2a9ed`, placar **54/190**.
Veredito: **BLOCKED** · **NAO-FLASHABLE** · HW=0 · `authorizes=false`.
Sem flash, sem push, sem leitura de hardware nesta lane.

## Eixo

Desenho de presença do subsistema vmalloc em si — superfícies
(`/proc/vmallocinfo`, campos `VmallocTotal/VmallocUsed/VmallocChunk`
de `/proc/meminfo`, `/proc/config.gz`, linha de faixa no log, debugfs
candidata, símbolos candidatos), config candidata, áreas virtuais
candidatas, métricas e operações (`vmalloc/vzalloc/vfree/vmap/vunmap`
e candidatas) — antes de qualquer alocação ou mapeamento.

## Regra central: presença null, sem área alegada

- Toda célula de presença/valor é `null`: nem existe nem não existe.
  Listar superfície, config ou área é pergunta, não prova.
- **Nenhuma área é alegada**: `inicio`, `fim`, `tamanho`,
  `alinhamento` e `guard` ficam `null` em todas as áreas candidatas.
  Sem faixa, sem mapa virtual, sem dimensionamento.
- `medido`/`executado` são `"NAO-ALEGADO"` — nunca `true` nem
  `false`, porque offline nenhum dos dois tem fonte.
- Config candidata não afirma existência na árvore 7.3 nem valor
  `=y`/`=n`/número; vmalloc de outro SoC/distro/Android não transfere
  ao rodin.
- Cobertura é contagem de perguntas null, não de provas; não move o
  placar 54/190.

## Artefatos (staging, owns desta lane)

- `lab/swarm/w16-73-vmalloc16/vmalloc16_matriz.py` — matriz canônica
  (superfícies, config, áreas, métricas, operações, regras, riscos).
- `lab/swarm/w16-73-vmalloc16/vmalloc16_model.py` — inventário
  pinado BLOCKED a partir da matriz.
- `lab/swarm/w16-73-vmalloc16/vmalloc16_check.py` — checker
  fail-closed (stdlib, offline, somente leitura): reprova chave
  extra/ausente, tipo errado (`bool != int`, `"false" != false`),
  presença/área/valor preenchido, número fora da allowlist
  (placar/HW/cobertura), placar/cobertura divergentes e vazamento.
- `lab/swarm/w16-73-vmalloc16/vmalloc16_gen.py` — gera
  `inventario.json` + fixtures (1 pass, demais fail, uma mutação por
  alegação proibida).
- `lab/swarm/w16-73-vmalloc16/fixtures/` — ≥12 fixtures.
- `tests/test_swarm_w16_73_vmalloc16.py` — testes só desta lane.

## Como verificar (escopo estreito, sem pyc)

```sh
python3 -B lab/swarm/w16-73-vmalloc16/vmalloc16_gen.py
python3 -B lab/swarm/w16-73-vmalloc16/vmalloc16_check.py
python3 -B -m unittest tests.test_swarm_w16_73_vmalloc16 -v
```

## Travamento

Flip, leitura de `vmallocinfo` em hardware, alocação vmalloc e
execução em HW exigem OK explícito do Deivison, com bloco único e
ação nomeada. Até lá: BLOCKED, NAO-FLASHABLE, HW=0,
`authorizes=false`.
