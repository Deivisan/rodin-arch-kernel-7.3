# w9-73-sched9 (7.3, offline HW=0, NAO-FLASHABLE) — EAS/energy model MT6899

> **Registro histórico (superseded):** o placar citado neste arquivo, 54/190 stale, é da época da lane; o vigente é **85,26% @04c4667 (162/190 @04c4667)**, teto 88,95% @04c4667, HW=0 — ver `docs/GATES-E-PLACAR.md`.

Owns: `lab/swarm/w9-73-sched9/**`, `docs/swarm/w9-73-sched9.md`,
`tests/test_swarm_w9_73_sched9.py`. Staging sem push/flash/reboot/UFS.
Invariantes: `flashable=false`, `executar=false`, `authorizes=false`,
`enable_liberado=false`, `prova_hw=0`, `hw_validado_pct=0`,
`acoes_permitidas=[]`, placar **54/190** (delta 0); teto
`DESENHO_COMPLETO_PEDIR_REVISAO_ENABLE_PROIBIDO`.

## Eixo novo

Nao havia lane sched na 7.3 (`docs/swarm/*sched*` vazio); opp
(w1/w3/w6) fixou endpoints/dono/intake, nao scheduler. Esta lane
modela **EAS/energy model + capacidade por cluster + uclamp** como
desenho offline honesto: o que nao tem fonte primaria fica `null`,
nunca estimado a partir de frequencia, nome de cluster ou outro SoC.

## Clusters (endpoints opp, HW 6.6 — nao provam DVFS/EAS 7.3)

| cluster | policy | cpus | MHz | capacity-dmips-mhz | dynamic-power |
|---|---|---|---|---|---|
| little | policy0 | 0-3 | 300-2100 | `null` | `null` |
| big | policy4 | 4-6 | 400-3000 | `null` | `null` |
| prime | policy7 | 7 | 1000-3250 | `null` | `null` |

`capacity_ratio`, `idle_power_mw`, `capacidade_fonte`,
`energy_model_presente` e `eas_elegivel` tambem `null` por cluster.
Capacidade derivada de MHz maximo seria invencao: dmips/MHz exige
fonte primaria (DT vendor/headers) ou medicao, nenhuma nesta lane.

## Energy model / EAS / uclamp

- `energy_model.presente=null`, `perf_domain_count=null`,
  `cost_model=null`, `sched_energy_aware=null`, `eas_ativo=null`;
  `eas_afirmado=false`, `em_afirmado=false`. EAS nao e alegado ativo
  nem ausente: estado desconhecido.
- **uclamp nunca alegado aplicado**: `uclamp.aplicado=false`,
  `afirmado_aplicado=false`, `presente=null`, `min_pct=null`,
  `max_pct=null`, `latency_sensitive=null`. Nenhum valor de
  `uclamp.min/max` e proposto, recomendado ou dito vigente.
- `governor_afirmado=null`, `coleta_executada=false`: nenhum comando
  roda nesta lane; sysfs/cgroup sched sao proibicoes, nao desenho.

## Lacunas e proibicoes

Lacunas travadas no checker: capacity sem fonte, energy-model sem
fonte, dynamic-power sem fonte, uclamp desconhecido, EAS
desconhecido, OPP intermediarios sem coleta, tensao por OPP,
thermal/LVTS ausente. 12 proibicoes bloqueadas (`proibicoes.json`):
capacity/EM/dynamic-power inventados, EAS ativo alegado, uclamp
aplicado/min-max inventados, governor alegado, escrever sysfs
sched, set uclamp cgroup, set sched_energy_aware, coleta HW nesta
lane, flash/reboot/UFS.

## Checker, fixtures, testes

Modulos prefixados `sched9_` (`sched9_modelo.py`,
`sched9_checker.py`). Fail-closed: bool/int exatos (`0`/`"false"`/
bool-como-int rejeitados), allowlist exata de chaves, clusters/
lacunas/proibicoes/fontes em ordem e conjunto exatos, nulls
obrigatorios, anti-contrabando em texto (capacity com numero,
"uclamp aplicado", sysfs, flash, IP, caminho home). 29 fixtures
negativas de 1 defeito; `run.sh` confere rc de todas.

```sh
sh lab/swarm/w9-73-sched9/run.sh
python3 -B -m unittest tests/test_swarm_w9_73_sched9.py -v
```

## Fora desta lane

Fonte primaria de capacity/EM, coleta read-only autorizada,
thermal/LVTS, dono cpufreq (opp3) e qualquer enable de EAS/uclamp:
exige prova separada + OK explicito do Deivison. Sem isso, NO_GO.
