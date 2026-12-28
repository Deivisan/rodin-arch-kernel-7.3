# w16-73-softirq16 — softirq/tasklet: desenho de presença null, sem latência alegada (BLOCKED)

> **Registro histórico (superseded):** o placar citado neste arquivo, 54/190 stale, é da época da lane; o vigente é **85,26% @04c4667 (162/190 @04c4667)**, teto 88,95% @04c4667, HW=0 — ver `docs/GATES-E-PLACAR.md`.

**NAO-FLASHABLE, HW=0, verdict BLOCKED, `authorizes=false`, placar
54/190, zero leitura de contador, zero disparo, zero hardware.** Owns
`lab/swarm/w16-73-softirq16/**`, este doc,
`tests/test_swarm_w16_73_softirq16.py`. Kernel 7.3, rodin/MT6899.
Staging local, sem push/flash.

## Eixo novo (não duplica irq12/sched9/timer12)

A lane irq12 desenhou affinity/wake/GIC, sched9 o escalonador e
timer12 os timers. Nenhuma desenhou a **presença do bottom-half
softirq/tasklet em si**: quais superfícies existiriam, o que a
configuração candidata diria, quais vetores e tasklets haveria, quais
métricas seriam lidas e quais operações seriam desenhadas. É esse o
eixo — ortogonal a IRQ/escalonador/timer: antes de relacionar
softirq a qualquer um deles, é preciso provar que o subsistema existe
neste kernel/rootfs. **Nenhuma latência é alegada nesta lane**: não há
latência de entrada, de execução nem de agendamento de tasklet
afirmada em lugar nenhum, nem contagem, backlog ou tempo de ksoftirqd.

## O que está pinado (76 perguntas, todas `null`/`NAO-PROVADO`)

- **Superfícies (6 × 3)**: `proc_softirqs` (contadores por vetor/CPU
  como vocabulário), `proc_stat_softirq`, `trace_softirq`,
  `threads_ksoftirqd`, `dmesg_softirq`, `proc_cmdline` — `presenca`,
  `legivel` e `formato_confirmado` `null`, `medido="NAO-ALEGADO"`.
  Vocabulário listado é pergunta a confirmar: softirq existir no
  kernel genérico não prova contador legível, trace event habilitado
  nem thread ksoftirqd neste rootfs. Nem `presenca=true` nem
  `presenca=false` passam: afirmar ausência sem fonte fecha uma
  investigação que nem abriu (r5).
- **Configuração (8 células `null`)**: `config_preempt_rt`,
  `config_preempt_dynamic`, `config_threadirqs`,
  `config_irq_time_accounting`, `config_trace_irqflags`,
  `config_debug_atomic_sleep`, `config_rcu_nocb_cpu`,
  `evidencia_ref`. Nomes são candidatos de vocabulário: não se afirma
  que existam na árvore 7.3 do rodin, nem valor `=y`/`=n`/número. Só
  a fonte primária (config do kernel 7.3 do rodin + cmdline real)
  responde, e ela não foi lida aqui.
- **Vetores (10 × 2)**: `hi`, `timer`, `net_tx`, `net_rx`, `block`,
  `irq_poll`, `tasklet`, `sched`, `hrtimer`, `rcu` — `presenca` e
  `contagem` `null`, `medido="NAO-ALEGADO"`. Nome de classe conhecido
  não prova vetor ativo nem contagem neste kernel (s2); relação com
  IRQ/timer é irq12/timer12 e não entra aqui.
- **Tasklets (4 × 2)**: `tasklet_classico`, `tasklet_hi`,
  `tasklet_por_cpu`, `tasklet_threaded_candidato` — `presenca` e
  `pendente` `null`, `medido="NAO-ALEGADO"`. Tasklet desenhado não
  prova tasklet registrado, pendente nem ligado a driver algum (s3).
- **Métricas (7 × 2)**: `contagem_por_vetor`, `contagem_por_cpu`,
  `latencia_entrada`, `latencia_execucao`,
  `latencia_agendamento_tasklet`, `tempo_ksoftirqd`,
  `backlog_tasklet` — `valor` e `unidade_confirmada` `null`,
  `medido="NAO-ALEGADO"` pinado. O checker reprova qualquer número
  fora da allowlist (placar, HW, cobertura), então latência chutada
  não entra nem como exemplo. Contagem não prova latência, e
  latência média não provaria pior caso sob backlog/restart.
- **Operações (8 células `null` + `executado="NAO-ALEGADO"`)**:
  raise de softirq, schedule/hi-schedule/kill/disable-enable de
  tasklet, fallback ksoftirqd e restart por backlog são desenho
  apenas — nada disparado, nada executado alegado, sem latência
  alegada.

`null` tem legenda pinada: NAO-PROVADO + sem evidência + presença e
comportamento não afirmados + nenhuma contagem nem latência medida
alegada. A `cobertura` (76) é recomputada das estruturas pelo
checker; é contagem de perguntas, não de provas, e não move o
placar 54/190.

## Não-transferência (s1–s6), riscos (r1–r6) e travamento

Superfície listada não prova presença nem contador legível (s1);
vetor nomeado não prova vetor ativo (s2); operação desenhada não
prova raise executado (s4). Riscos centrais: latência inventada vira
promessa falsa de tempo real (r1), contagem chutada mascara vetor
quente (r2), tasklet assumido promete bottom-half inexistente (r3).
`travamento`: `flip_permitido`, `ok_explicito_deivison`,
`ler_softirq_hw`, `disparar_softirq` e `executar_hw` pinados
`false`; `bloco_unico/acao_nomeada/data_ok` `null` — preencher é OK
forjado e reprova.

## Checker/testes e saída do BLOCKED

`softirq16_check.py` + `softirq16_model.py` + `softirq16_matriz.py`
(stdlib, módulos prefixados `softirq16_`), fail-closed: chaves exatas
em todos os níveis, tipos estritos (`"false"` ≠ `false`, bool ≠ int),
conjuntos canônicos ordenados, células `null` pinadas,
`NAO-ALEGADO` pinado (nem `true` nem `false`), scan de números fora
da allowlist, cobertura recomputada, chave duplicada/vazio/JSON
inválido reprovam e varredura anti-vazamento. Fixtures: 44 (1 PASS na
forma BLOCKED + 43 FAIL por eixo). Testes:
`python3 -B -m unittest tests/test_swarm_w16_73_softirq16.py -v`
(≥12, scan restrito aos arquivos desta lane, sem IP/caminho-home/
pycache, teste só da lane).

Saída do BLOCKED, nesta ordem e só com OK explícito do Deivison
nomeando ação e um único bloco: fonte primária (config do kernel 7.3
do rodin + cmdline) respondendo configuração; leitura RO das
superfícies softirq em hardware já validado para presença/formato
reais; só então qualquer medição de contagem ou latência, fora deste
inventário.
