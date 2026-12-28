# w15-73-compaction15 — compaction: desenho, presenca null, sem compactacao alegada (7.3)

> **Registro histórico (superseded):** o placar citado neste arquivo, 54/190 stale, é da época da lane; o vigente é **85,26% @04c4667 (162/190 @04c4667)**, teto 88,95% @04c4667, HW=0 — ver `docs/GATES-E-PLACAR.md`.

Lane `w15-73-compaction15`, kernel 7.3 rodin, base `1f7476c`, placar 54/190.
**NAO-FLASHABLE, HW=0, `authorizes=false`, `executar=false`,
`compactacao_alegada=false`.** Travas: zero flash/reboot/escrita UFS/rodin,
zero disparo de compactacao, zero escrita em sysctl/sysfs de compaction,
zero merge/delete/force/push nesta lane.

Eixo: compaction de memoria como **desenho de presenca null**. Nenhuma
presenca e afirmada: `presenca`, `config_presenca` e `valor_atual` de
todo no sao `null` (nao medidos) — config do kernel, daemon kcompactd,
sysctls de proatividade/extfrag, entrada procfs/sysfs, interacao com
THP e contadores vmstat seguem desconhecidos ate fonte primaria.
Nenhuma compactacao foi disparada, observada ou alegada; a matriz nao
prova que compaction exista, que o kcompactd rode, qual o nivel de
fragmentacao ou qualquer valor vigente no aparelho.

## Matriz (resumo; fonte executavel: `matriz.json`, 12 nos x 5 gates)

| No | Tipo | Teto | G0 | G1-G4 | Presenca |
|---|---|---|---|---|---|
| compaction-core | mm | desenho | desenho | desenho | null |
| direct-compaction | alocacao | desenho | desenho | desenho | null |
| page-migration | migracao | desenho | desenho | desenho | null |
| kcompactd | daemon | tbd | tbd | bloqueado | null |
| proactive-compaction | proativo | tbd | tbd | bloqueado | null |
| compact-memory-proc | procfs | tbd | tbd | bloqueado | null |
| proactiveness-extfrag-sysctl | sysctl | tbd | tbd | bloqueado | null |
| sysfs-node-compact | sysfs | tbd | tbd | bloqueado | null |
| thp-interacao | hugepage | tbd | tbd | bloqueado | null |
| vmstat-compact-contadores | vmstat | tbd | tbd | bloqueado | null |
| disparar-compactacao-real | proibido | proibido | proibido | proibido | null |
| escrever-sysctl-compaction | proibido | proibido | proibido | proibido | null |

Status: `proibido < bloqueado < tbd < desenho`; `ativo`/`presente` nao
existem no vocabulario. `desenho` e so a interface generica desenhada
(core de compaction, direct compaction no caminho de alocacao e
migracao de paginas como conceito) — nao e presenca, nao e daemon
rodando e nao e compactacao executada. Nos `tbd` (kcompactd, proativo,
procfs, sysctl, sysfs, THP, vmstat) ficam `bloqueado` apos o G0: sem
fonte primaria nao avancam por analogia com outro SoC/distro.
`disparar-compactacao-real` e `escrever-sysctl-compaction` sao
`proibido` **em todos os gates, inclusive G4**.

## Gates

G0 fonte primaria ou rota fechada (presenca segue null) -> G1 desenho
sem flip e sem compactar -> G2 desenho revisado offline, nenhum valor
afirmado -> G3 revisao offline HW0 -> G4 HW so com OK explicito do
Deivison; mesmo em G4 esta lane nao executa (`executar=false`), quem
executa e lane futura autorizada.

## Checker + fixtures

`compaction15_checker.py` (stdlib, fail-closed) reprova: qualquer
`presenca`/`config_presenca`/`valor_atual` nao-null, `authorizes`/
`flashable`/`executar`/`compactacao_alegada` != false, `hw` != 0
(bool incluso), placar/lane/kernel/base divergentes, `acoes_agora`
nao vazia, gate fora de G0..G4 ou com flip/compactar, celula
ausente/duplicada/orfa, campo extra, status fora do vocabulario ou
acima do teto ou fora do padrao exato do teto, proibido fora de
`proibido`, contrabando textual (compactacao/kcompactd/presenca
alegados) e valor numerico de sysctl/config/contador alegado na
evidencia. Fixtures executaveis: 1 pass + 21 fail, mutacao unica
cada, geradas por `compaction15_gen.py`.

## Nao rodado

Hardware nenhum; zero flash/reboot/UFS/rodin; nenhum disparo de
compactacao, nenhuma leitura ou escrita de sysctl/sysfs/procfs/vmstat
do aparelho; QEMU nao rodado (matriz/checker sao stdlib offline e
QEMU nao provaria presenca no rodin). Presenca segue null em todos
os nos.
