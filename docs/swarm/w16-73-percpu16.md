# w16-73-percpu16 (7.3, offline HW=0, NAO-FLASHABLE) — percpu presenca null

> **Registro histórico (superseded):** o placar citado neste arquivo, 54/190 stale, é da época da lane; o vigente é **85,26% @04c4667 (162/190 @04c4667)**, teto 88,95% @04c4667, HW=0 — ver `docs/GATES-E-PLACAR.md`.

Owns: `lab/swarm/w16-73-percpu16/**`, `docs/swarm/w16-73-percpu16.md`,
`tests/test_swarm_w16_73_percpu16.py`. Staging sem push/flash/reboot/UFS.
Invariantes: `flashable=false`, `executar=false`, `authorizes=false`,
`enable_liberado=false`, `prova_hw=0`, `hw_validado_pct=0`,
`acoes_permitidas=[]`, placar **54/190** (delta 0); teto
`DESENHO_COMPLETO_PEDIR_REVISAO_ENABLE_PROIBIDO`.

## Eixo novo

Nao havia lane percpu na 7.3. Sched9 (EAS/capacidade null) e cpuidle9
citam consumidores por CPU, mas nao provam presenca, compilacao nem
alocacao percpu. Esta lane desenha a **matriz de mecanismos percpu**
como presenca desconhecida: tudo sem fonte primaria fica `null`,
nunca estimado a partir de nome de mecanismo, cluster (little/big/
prime), contagem de CPUs de outra lane ou outro SoC/kernel.

## Matriz (16 linhas, ordem travada)

`static-percpu`, `dynamic-alloc`, `this-cpu-ops`, `percpu-counter`,
`percpu-ref`, `percpu-rwsem`, `pcpu-chunk-allocator`,
`first-chunk-reserved`, `cpuhp-percpu`, `irq-percpu`, `sched-percpu`,
`cpuidle-percpu`, `cpufreq-percpu`, `net-percpu-stats`,
`block-percpu`, `mm-percpu-pageset`.

Por linha: `presente=null`, `fonte=null`, `tamanho_bytes=null`,
`alinhamento_bytes=null`, `nr_cpus_alocado=null`, `chunk_bytes=null`;
`alocacao_alegada=false`, `alocacao_executada=false`,
`afirmado=false`, `provado_rodin=false`. Presenca nao e alegada nem
negada: `presente=false` tambem falha no checker (desconhecido nao e
ausente). **Sem alocacao alegada**: nenhuma variavel, chunk ou area e
dita alocada, reservada ou dimensionada nesta lane.

## Alocador, mascaras, hotplug, coleta

- `alocador`: `presente/tipo/fonte/first_chunk_bytes/reserved_bytes/
  chunk_size_bytes/nr_chunks/utilizacao_pct/fragmentacao_pct` todos
  `null`; `alegado=false`, `executado=false`. Tipo embed/atom nao e
  chutado.
- `mascaras_cpu`: `nr_cpu_ids/possible/present/online/fonte` `null`.
  Os 8 CPUs dos clusters sched nao fixam `nr_cpu_ids` percpu.
- `hotplug`: `cpuhp_presente/callbacks/estado/fonte` `null`,
  `alegado=false`, `executado=false`; nenhum callback e proposto.
- `coleta`: `executada=false`, `afirmada=false`, `fonte/metodo=null`;
  nenhum comando roda nesta lane.

## Lacunas e proibicoes

10 lacunas travadas (presenca, tipo do alocador, first-chunk/reserved,
nr_cpu_ids, mascaras, tamanho/alinhamento, utilizacao/fragmentacao,
cpuhp, inventario de consumidores, config percpu). 12 proibicoes
bloqueadas em `proibicoes.json`: presenca/alocacao alegadas, alocacao
executada, tamanho/alinhamento, nr_cpus, chunk/first-chunk,
utilizacao/fragmentacao inventados, cpuhp/hotplug e this-cpu alegados,
escrever sysfs/proc percpu, coleta HW nesta lane, flash/reboot/UFS.

## Checker, fixtures, testes

Modulos prefixados `percpu16_` (`percpu16_matriz.py`,
`percpu16_modelo.py`, `percpu16_checker.py`). Fail-closed: bool/int
exatos (`0`/`"false"`/bool-como-int rejeitados), allowlist exata de
chaves, matriz/lacunas/proibicoes/fontes em ordem e conjunto exatos,
nulls obrigatorios, anti-contrabando em texto (chamada de alocacao,
tamanho com numero, sysfs/proc, flash, IP, caminho home). 33 fixtures
negativas de 1 defeito; `run.sh` confere rc de todas.

```sh
sh lab/swarm/w16-73-percpu16/run.sh
python3 -B -m unittest tests/test_swarm_w16_73_percpu16.py -v
```

## Fora desta lane

Fonte primaria de config/inventario percpu, coleta read-only
autorizada, dimensionamento de chunk/first-chunk e qualquer alocacao
ou enable: exige prova separada + OK explicito do Deivison. Sem isso,
NO_GO.
