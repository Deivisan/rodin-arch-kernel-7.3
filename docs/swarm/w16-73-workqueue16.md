# w16-73-workqueue16 — workqueue: desenho de presença null, sem worker alegado (BLOCKED)

> **Registro histórico (superseded):** o placar citado neste arquivo, 54/190 stale, é da época da lane; o vigente é **85,26% @04c4667 (162/190 @04c4667)**, teto 88,95% @04c4667, HW=0 — ver `docs/GATES-E-PLACAR.md`.

**NAO-FLASHABLE, HW=0, verdict BLOCKED, `authorizes=false`, placar
54/190, zero worker criado, zero work enfileirado, zero hardware.**
Owns `lab/swarm/w16-73-workqueue16/**`, este doc,
`tests/test_swarm_w16_73_workqueue16.py`. Kernel 7.3, rodin/MT6899.
Staging local, sem push/flash.

## Eixo novo

Nenhuma lane anterior desenhou a presença da workqueue em si: as filas
de sistema (`system_wq`, `system_highpri_wq`, `system_long_wq`,
`system_unbound_wq` como vocabulário), `alloc_workqueue`, threads
`kworker`, flags (`WQ_UNBOUND`, `WQ_FREEZABLE`, `WQ_MEM_RECLAIM`,
`WQ_HIGHPRI`, `WQ_CPU_INTENSIVE`, `WQ_SYSFS`) e operações
(`queue_work`/`queue_delayed_work`/`flush_workqueue`/
`cancel_work_sync`/`mod_delayed_work`/`destroy_workqueue`)
existiriam neste kernel/rootfs, com qual config e quem consumiria
isso. É esse o eixo — desenho de presença, ortogonal a driver/DTS e
a escalonador: antes de assumir execução assíncrona, flush seguro ou
congelamento em suspend, é preciso provar que a fonte existe neste
kernel. **Nenhum worker é alegado nesta lane**: não há pid, cpu,
`max_active`, work item, enfileiramento nem execução afirmados em
lugar nenhum — o checker reprova qualquer número fora da allowlist,
então pid/cpu chutado não entra nem como exemplo.

## O que está pinado (57 perguntas, todas `null`/`NAO-PROVADO`)

- **Superfícies (6 × 3)**: `system_wq`, `system_highpri_wq`,
  `system_long_wq`, `system_unbound_wq`, `alloc_workqueue_api`,
  `kworker_threads` — `presenca`, `utilizavel` e
  `semantica_confirmada` `null`, `worker_criado="NAO-ALEGADO"`.
  Vocabulário listado é pergunta: workqueue no kernel genérico não
  prova config nem semântica idêntica no rodin. Nem
  `presenca=true` nem `presenca=false` passam: afirmar ausência sem
  fonte fecha uma investigação que nem abriu (r5).
- **Configuração (7 células `null`)**:
  `config_wq_power_efficient_default`, `wq_power_efficient_param`,
  `unbound_cpumask`, `workqueue_watchdog_threshold`,
  `max_active_default`, `rescuer_thread`, `evidencia_ref`. Só a
  fonte primária (config do kernel 7.3 do rodin + parâmetros do
  rootfs Arch) responde, e ela não foi lida aqui.
- **Flags (6 × 2)**: suporte e efeito `null`, `worker_criado`
  pinado. `WQ_FREEZABLE` listado não prova congelamento em suspend;
  `WQ_MEM_RECLAIM` não prova rescuer sob pressão (s2, r3/r6).
- **Operações (6 × 2)**: presença/semântica `null`,
  `executada="NAO-ALEGADO"` (nem `true` nem `false`). Flush/cancel
  desenhado não prova work concluído nem seguro liberar (r2).
- **Consumidores (4 × 2)**: `drm_display`, `mmc_storage`,
  `wifi_connsys`, `usb_gadget` — `presenca` e `usa_workqueue`
  `null`, `acao_tomada="NAO-ALEGADO"`. Consumidor listado não prova
  uso de workqueue nem work enfileirado (s5); Android/desktop de
  outro contexto não transfere (s6).

`null` tem legenda pinada: NAO-PROVADO + sem evidência + presença e
comportamento não afirmados + nenhum worker alegado. A `cobertura`
(57) é recomputada das estruturas pelo checker; é contagem de
perguntas, não de provas, e não move o placar 54/190.

## Não-transferência (s1–s6), riscos (r1–r6) e travamento

Fila não prova workqueue/config (s1); flag não prova suporte (s2);
desenho não prova worker/pid (s3); queue desenhado não prova work
executado (s4). Riscos: worker inventado vira prova falsa de
execução assíncrona (r1), flush assumido trata pendente como
concluído (r2), freezable assumido suspende fila que talvez não
congele (r3), unbound assumido espalha work sem prova de afinidade
(r4). `travamento`: `flip_permitido`, `ok_explicito_deivison`,
`criar_worker_hw`, `enfileirar_work_hw` e `executar_hw` pinados
`false`; `bloco_unico/acao_nomeada/data_ok` `null` — preencher é
OK forjado.

## Checker/testes e saída do BLOCKED

`workqueue16_check.py` + `workqueue16_model.py` (stdlib, prefixo
`workqueue16_`), fail-closed: chaves exatas, tipos estritos
(`"false"` ≠ `false`, bool ≠ int), conjuntos canônicos ordenados,
células `null` pinadas, `NAO-ALEGADO` pinado, scan de números fora
da allowlist, cobertura recomputada, chave duplicada/vazio/JSON
inválido reprovam, varredura anti-vazamento. Fixtures: 37 (1 PASS
BLOCKED + 36 FAIL por eixo). Testes:
`python3 -B -m unittest tests/test_swarm_w16_73_workqueue16.py -v`
(≥12, scan restrito a esta lane, sem IP/caminho-home/pycache).

Saída do BLOCKED, nesta ordem e só com OK explícito do Deivison
nomeando ação e um único bloco: fonte primária (config 7.3 do rodin
+ parâmetros do rootfs) respondendo configuração; leitura RO de
filas/workers em hardware já validado para presença real; só então
qualquer enfileiramento por consumidor, fora deste inventário.
