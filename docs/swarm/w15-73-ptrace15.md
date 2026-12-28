# w15-73-ptrace15 — ptrace/yama: desenho, presenca null, sem attach (7.3)

> **Registro histórico (superseded):** o placar citado neste arquivo, 54/190 stale, é da época da lane; o vigente é **85,26% @04c4667 (162/190 @04c4667)**, teto 88,95% @04c4667, HW=0 — ver `docs/GATES-E-PLACAR.md`.

Lane `w15-73-ptrace15`, kernel 7.3 rodin, base `8a523e0`, placar 54/190.
**NAO-FLASHABLE, HW=0, `authorizes=false`, `executar=false`,
`attach_alegado=false`.** Travas: zero flash/reboot/escrita UFS/rodin,
zero attach em processo real, zero relaxamento de ptrace_scope, zero
merge/delete/force/push nesta lane.

Eixo: ptrace/yama como **desenho de presenca null**. Nenhuma presenca e
afirmada: `presenca`, `config_presenca` e `valor_atual` de todo no sao
`null` (nao medidos) — config do kernel, sysctl do yama, binarios
gdb/strace e comportamento em runtime seguem desconhecidos ate fonte
primaria. Nenhum attach foi feito, tentado ou alegado; a matriz nao
prova que ptrace funcione, que o yama exista ou qual o scope vigente.

## Matriz (resumo; fonte executavel: `matriz.json`, 12 nos x 5 gates)

| No | Tipo | Teto | G0 | G1-G4 | Presenca |
|---|---|---|---|---|---|
| ptrace-syscall-arch | ptrace | desenho | desenho | desenho | null |
| yama-lsm | yama | tbd | tbd | bloqueado | null |
| ptrace-scope-sysctl | yama | tbd | tbd | bloqueado | null |
| pr-set-ptracer | prctl | desenho | desenho | desenho | null |
| dumpable-prctl | prctl | desenho | desenho | desenho | null |
| cap-sys-ptrace | capability | desenho | desenho | desenho | null |
| seccomp-ptrace-interacao | seccomp | tbd | tbd | bloqueado | null |
| proc-pid-mem | procfs | tbd | tbd | bloqueado | null |
| gdb-strace-userspace | userspace | tbd | tbd | bloqueado | null |
| audit-ptrace | audit | tbd | tbd | bloqueado | null |
| attach-processo-real | proibido | proibido | proibido | proibido | null |
| relaxar-ptrace-scope | proibido | proibido | proibido | proibido | null |

Status: `proibido < bloqueado < tbd < desenho`; `ativo`/`presente` nao
existem no vocabulario. `desenho` e so a interface generica desenhada
(syscall, PR_SET_PTRACER, dumpable, CAP_SYS_PTRACE como conceito) — nao
e presenca, nao e permissao concedida e nao e attach. Nos `tbd`
(yama, scope, seccomp, proc-pid-mem, gdb/strace, audit) ficam
`bloqueado` apos o G0: sem fonte primaria nao avancam por analogia com
outro SoC/distro. `attach-processo-real` e `relaxar-ptrace-scope` sao
`proibido` **em todos os gates, inclusive G4**.

## Gates

G0 fonte primaria ou rota fechada (presenca segue null) -> G1 desenho
sem flip e sem attach -> G2 desenho revisado offline, nenhum valor
afirmado -> G3 revisao offline HW0 -> G4 HW so com OK explicito do
Deivison; mesmo em G4 esta lane nao executa (`executar=false`), quem
executa e lane futura autorizada.

## Checker + fixtures

`ptrace15_checker.py` (stdlib, fail-closed) reprova: qualquer
`presenca`/`config_presenca`/`valor_atual` nao-null, `authorizes`/
`flashable`/`executar`/`attach_alegado` != false, `hw` != 0 (bool
incluso), placar/lane/kernel/base divergentes, `acoes_agora` nao
vazia, gate fora de G0..G4 ou com flip/attach, celula
ausente/duplicada/orfa, campo extra, status fora do vocabulario ou
acima do teto ou fora do padrao exato do teto, proibido fora de
`proibido`, contrabando textual (attach/strace/gdb alegado, presenca
afirmada) e valor numerico de scope/config alegado na evidencia.
Fixtures executaveis: 1 pass + 20 fail, mutacao unica cada, geradas
por `ptrace15_gen.py`.

## Nao rodado

Hardware nenhum; zero flash/reboot/UFS/rodin; nenhum attach, strace,
gdb, leitura de sysctl ou de /proc de processo alheio; QEMU nao rodado
(matriz/checker sao stdlib offline e QEMU nao provaria presenca no
rodin). Presenca segue null em todos os nos.
