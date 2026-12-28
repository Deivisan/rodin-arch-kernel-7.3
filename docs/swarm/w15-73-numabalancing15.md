# w15-73-numabalancing15 — NUMA balancing: desenho, presenca null (7.3)

> **Registro histórico (superseded):** o placar citado neste arquivo, 54/190 stale, é da época da lane; o vigente é **85,26% @04c4667 (162/190 @04c4667)**, teto 88,95% @04c4667, HW=0 — ver `docs/GATES-E-PLACAR.md`.

Lane `w15-73-numabalancing15`, kernel 7.3 rodin, base `1f7476c`, placar 54/190.
**NAO-FLASHABLE, HW=0, `authorizes=false`, `executar=false`,
`balancing_alegado=false`.** Travas: zero flash/reboot/escrita UFS/rodin,
zero habilitacao de balancing, zero merge/delete/force/push nesta lane.

Eixo: NUMA balancing como **desenho de presenca null**. Nenhuma presenca e
afirmada: `presenca`, `config_presenca` e `valor_atual` de todo no sao
`null` (nao medidos) — config do kernel, sysctl, topologia, sysfs e
userspace seguem desconhecidos ate fonte primaria. **MT6899 NUMA nao e
alegado**: nao se afirma que o SoC tenha nos NUMA, nem que nao tenha;
telefone ARM pode expor um unico node, varios, ou nenhum balancing, e
esta lane nao decide isso. A matriz nao prova que balancing exista,
esteja ligado ou migre paginas no rodin.

## Matriz (resumo; fonte executavel: `matriz.json`, 12 nos x 5 gates)

| No | Tipo | Teto | G0 | G1-G4 | Presenca |
|---|---|---|---|---|---|
| autonuma-conceito | mm | desenho | desenho | desenho | null |
| scan-pte-conceito | mm | desenho | desenho | desenho | null |
| fault-migracao-conceito | mm | desenho | desenho | desenho | null |
| mbind-mempolicy-conceito | syscall | desenho | desenho | desenho | null |
| migrate-pages-conceito | syscall | desenho | desenho | desenho | null |
| config-numa-balancing | config | tbd | tbd | bloqueado | null |
| sysctl-numa-balancing | sysctl | tbd | tbd | bloqueado | null |
| topologia-numa-mt6899 | topologia | tbd | tbd | bloqueado | null |
| nodes-sysfs | sysfs | tbd | tbd | bloqueado | null |
| numactl-userspace | userspace | tbd | tbd | bloqueado | null |
| habilitar-numa-balancing-rodin | proibido | proibido | proibido | proibido | null |
| alegar-numa-mt6899 | proibido | proibido | proibido | proibido | null |

Status: `proibido < bloqueado < tbd < desenho`; `ativo`/`presente` nao
existem no vocabulario. `desenho` e so a interface generica desenhada
(autoNUMA, scan de PTE, fault/migracao, mbind/mempolicy, migrate_pages
como conceito) — nao e presenca, nao e topologia e nao e balancing
ligado. Nos `tbd` (config, sysctl, topologia MT6899, nodes sysfs,
numactl) ficam `bloqueado` apos o G0: sem fonte primaria nao avancam por
analogia com outro SoC/distro. `habilitar-numa-balancing-rodin` e
`alegar-numa-mt6899` sao `proibido` **em todos os gates, inclusive G4**.

## Gates

G0 fonte primaria ou rota fechada (presenca segue null) -> G1 desenho
sem flip e sem habilitar -> G2 desenho revisado offline, nenhum valor
afirmado -> G3 revisao offline HW0 -> G4 HW so com OK explicito do
Deivison; mesmo em G4 esta lane nao executa (`executar=false`), quem
executa e lane futura autorizada.

## Checker + fixtures

`numabalancing15_checker.py` (stdlib, fail-closed) reprova: qualquer
`presenca`/`config_presenca`/`valor_atual` nao-null, `authorizes`/
`flashable`/`executar`/`balancing_alegado` != false, `hw` != 0 (bool
incluso), placar/lane/kernel/base divergentes, `acoes_agora` nao
vazia, gate fora de G0..G4 ou com flip/habilitar, celula
ausente/duplicada/orfa, campo extra, status fora do vocabulario ou
acima do teto ou fora do padrao exato do teto, proibido fora de
`proibido`, contrabando textual (NUMA do MT6899 alegado, balancing
ligado, presenca afirmada) e valor numerico de sysctl/config/nodes
alegado na evidencia. Fixtures executaveis: 1 pass + 21 fail, mutacao
unica cada, geradas por `numabalancing15_gen.py`.

## Nao rodado

Hardware nenhum; zero flash/reboot/UFS/rodin; nenhuma leitura de
sysctl/sysfs/proc, nenhum numactl, nenhuma migracao de paginas; QEMU
nao rodado (matriz/checker sao stdlib offline e QEMU nao provaria
topologia nem presenca no rodin). Presenca segue null em todos os nos.
