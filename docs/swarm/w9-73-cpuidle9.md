# w9-73-cpuidle9 — estados idle PSCI (7.3 rodin/MT6899)

> **Registro histórico (superseded):** o placar citado neste arquivo, 54/190 stale, é da época da lane; o vigente é **85,26% @04c4667 (162/190 @04c4667)**, teto 88,95% @04c4667, HW=0 — ver `docs/GATES-E-PLACAR.md`.

**NAO-FLASHABLE, HW=0, offline, placar 54/190.** Nenhum estado idle
executado ou alegado, `rtcwake` proibido, `authorizes=false`/
`executar=false`/`flashable=false` invariantes. Teto é pedir revisão
— nunca autorização. Sem push/flash/suspend nesta lane.

Owns: `lab/swarm/w9-73-cpuidle9/**`, `docs/swarm/w9-73-cpuidle9.md`,
`tests/test_swarm_w9_73_cpuidle9.py`. Módulos únicos `cpuidle9_*`.

## Eixo novo vs idle/suspend/opp anteriores

Não havia doc `*idle*` no swarm: suspend (w1/w3/w7) tratou
s2idle/deep, fontes de wakeup e política userspace; opp (w1/w3/w6)
tratou endpoints/DVFS e intake de coleta. Nenhuma tratou o **cpuidle
em si**: quais estados idle existiriam via PSCI, o que cada um
alegaria, e o que continua desconhecido. É este eixo.

## Estados desenhados (nenhum alegado)

| estado | entry | nível | alegado | latência/residência |
|---|---|---|---|---|
| wfi-standby | wfi | core | não | `null`/`null` |
| core-power-down-psci | psci | core | não | `null`/`null` |
| cluster-power-down-hipotetico | psci | cluster | **nunca** | `null`/`null` |
| system-deep-hipotetico | psci | system | **nunca** | `null`/`null` |

- `psci_power_state=null` em todos: o parâmetro PSCI real do MT6899
  não foi inventariado; inventar valor (downstream/QEMU) reprova.
- Latência de saída e residência mínima são `null` honesto: número
  importado de outro aparelho, de QEMU ou de downstream reprova.
  Sem esses números não há governor selecionável (`selecionado=null`,
  candidatos de desenho: menu/teo) nem alegação de economia.
- **Cluster power-down nunca alegado**: `cluster_power_down_alegado`
  é `false` estrito em todos os estados; provar exigiria prova HW de
  que o último core derruba o cluster — fora desta lane.
- Idle ≠ suspend: esta lane não autoriza `rtcwake`, escrita em
  `/sys/power/state`, wakealarm, disable/governor de cpuidle,
  cpu-hotplug nem chamada PSCI manual (14 proibidos, conjunto exato).

## Matriz 4×3=12 (recomputada célula a célula)

Estados × evidência (nenhuma/sintética/qemu): WFI fica
`desenho-wfi-sem-autorizacao` (3), core-PSCI
`bloqueado-psci-sem-inventario-ro` (3), cluster/system
`bloqueado-nunca-alegado-sem-prova-hw` (6). Evidência sintética/QEMU
nunca fecha gate: só adiciona `evidencia-nao-prova-hw` ao `faltam`
(`inventario-ro-rodin`, `ok-explicito`, + prova HW p/ cluster/system).

## Parsers somente-leitura e checker

`cpuidle9_parsers.py`: snapshot sysfs `state<N>.<campo>=<valor>`
(name/latency/residency/usage/time/disable) e lista de governors.
Vazio = `null` (desconhecido, nunca inventado); duplicata, campo/
governor desconhecido, índice com buraco e negativo são erro.
Snapshot parseado é intake rotulado: não preenche o spec.

`cpuidle9_checker.py` fail-closed: chaves exatas, flags só `false`
estrito (`0`/`"false"` bloqueiam), `hw_validado_pct=0` e placar
54/190 com bool≠int, negativo bloqueia, `sha256` malformado bloqueia,
`rc!=0` bloqueia, evidência sempre null/vazia (coleta não feita),
matriz recomputada, contrabando normalizado sem acento/caixa em
notas, IP/caminho home/string vazia bloqueiam. Teto
`CPUIDLE_OFFLINE_COMPLETO_PEDIR_REVISAO_EXECUCAO_PROIBIDA` (exit 0);
senão `BLOQUEADO_CPUIDLE9_SEM_EXECUCAO` (exit 1).
Fixtures: spec canônica PASS + 27 negativas de 1 defeito. Testes ≥12.

```sh
sh lab/swarm/w9-73-cpuidle9/run.sh
python3 -B -m unittest tests/test_swarm_w9_73_cpuidle9.py -v
```

Gates futuros (fora desta lane): inventário RO de cpuidle/PSCI no
rodin, fonte primária do `psci_power_state` por estado, medição de
latência/residência em HW — e só lane separada com OK explícito do
Deivison discute habilitar qualquer estado.
