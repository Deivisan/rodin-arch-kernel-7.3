# w17-73-journal17 — journal: desenho de presença, nenhum replay alegado

> **Registro histórico (superseded):** o placar citado neste arquivo, 54/190 stale, é da época da lane; o vigente é **85,26% @04c4667 (162/190 @04c4667)**, teto 88,95% @04c4667, HW=0 — ver `docs/GATES-E-PLACAR.md`.

Kernel 7.3 rodin (MT6899), base `f31aa90`, placar **54/190**.
Veredito: **BLOCKED** · **NAO-FLASHABLE** · HW=0 · `authorizes=false`.
Sem flash, sem push, sem escrita em UFS, sem leitura de hardware nesta lane.

## Eixo

Desenho de presença do journal de filesystem em si — superfícies
(`/proc/fs/jbd2` candidato, `/sys/fs/ext4/<dev>` candidato,
`/sys/fs/f2fs/<dev>` candidato, entrada candidata em debugfs,
`/proc/config.gz`, linha candidata de journal/recuperação no log,
símbolos candidatos), config candidata, transações candidatas
(descriptor, commit, revoke, checkpoint, superblock, roll-forward —
todas candidatas), métricas e operações (`replay`, recuperação,
checkpoint, commit, abort, fsync, montagem com journal — candidatas)
— antes de qualquer montagem, leitura da área de journal ou
recuperação. Não afirma qual filesystem roda no aparelho, nem julga
journald/systemd, pstore ou erofs.

## Regra central: presença null, sem replay alegado

- Toda célula de presença/valor é `null`: nem existe nem não existe.
  Listar superfície, config ou transação é pergunta, não prova.
- **Nenhum replay é alegado**: `sequencia`, `tamanho_blocos` e
  `modo_journal` ficam `null` em todas as transações candidatas, e
  `replay` fica `"NAO-ALEGADO"` — nunca `true` nem `false`, porque
  afirmar que o replay ocorreu ou que não ocorreu seriam, os dois,
  alegações sem fonte offline.
- `medido`/`executado` são `"NAO-ALEGADO"` pela mesma razão.
- `travamento.executar_replay=false` é permissão negada (não executar
  replay sem OK), não alegação sobre o passado do aparelho.
- Config candidata não afirma existência na árvore 7.3 nem valor
  `=y`/`=n`/número; journal de outro SoC/distro/Android não transfere
  ao rodin.
- Cobertura é contagem de perguntas null, não de provas; não move o
  placar 54/190.

## Artefatos (staging, owns desta lane)

- `lab/swarm/w17-73-journal17/journal17_matriz.py` — matriz canônica
  (superfícies, config, transações, métricas, operações, regras, riscos).
- `lab/swarm/w17-73-journal17/journal17_modelo.py` — inventário
  pinado BLOCKED a partir da matriz.
- `lab/swarm/w17-73-journal17/journal17_checker.py` — checker
  fail-closed (stdlib, offline, somente leitura): reprova chave
  extra/ausente, tipo errado (`bool != int`, `"false" != false`),
  presença/transação/valor preenchido, `replay` fora de
  `"NAO-ALEGADO"`, número fora da allowlist (placar/HW/cobertura),
  placar/cobertura divergentes e vazamento.
- `lab/swarm/w17-73-journal17/journal17_gen.py` — gera
  `inventario.json` + fixtures (1 pass, demais fail, uma mutação por
  alegação proibida).
- `lab/swarm/w17-73-journal17/fixtures/` — ≥12 fixtures.
- `tests/test_swarm_w17_73_journal17.py` — testes só desta lane.

## Como verificar (escopo estreito, sem pyc)

```sh
python3 -B lab/swarm/w17-73-journal17/journal17_gen.py
python3 -B lab/swarm/w17-73-journal17/journal17_checker.py
python3 -B -m unittest tests.test_swarm_w17_73_journal17 -v
```

## Travamento

Flip, leitura de journal em hardware, execução de replay/recuperação
e execução em HW exigem OK explícito do Deivison, com bloco único e
ação nomeada. Até lá: BLOCKED, NAO-FLASHABLE, HW=0,
`authorizes=false`.
