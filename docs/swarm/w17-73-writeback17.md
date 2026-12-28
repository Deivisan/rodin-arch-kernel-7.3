# w17-73-writeback17 — writeback: desenho, presenca null, sem flush alegado (7.3)

> **Registro histórico (superseded):** o placar citado neste arquivo, 54/190 stale, é da época da lane; o vigente é **85,26% @04c4667 (162/190 @04c4667)**, teto 88,95% @04c4667, HW=0 — ver `docs/GATES-E-PLACAR.md`.

Lane `w17-73-writeback17`, kernel 7.3 rodin, base `f31aa90`, placar 54/190.
**NAO-FLASHABLE, HW=0, `authorizes=false`, `executar=false`,
`flush_alegado=false`.** Travas: zero flash/reboot/escrita
UFS/rodin, zero flush/sync/fsync/fdatasync/syncfs real, zero escrita
em sysctl `vm.dirty_*`, zero merge/delete/force/push nesta lane.

Eixo: writeback como **desenho de presenca null**. Nenhuma presenca
e afirmada: `presenca`, `config_presenca` e `valor_atual` de todo no
sao `null` (nao medidos) — limites dirty vigentes em sysctl
(`dirty_ratio`, `dirty_background_ratio`, `dirty_expire_centisecs`,
`dirty_writeback_centisecs` e afins), paginas sujas vigentes,
writeback vigente, contadores (`nr_dirty`, `nr_writeback` e afins) e
threads flusher/wb vigentes seguem desconhecidos ate fonte primaria.
Nenhum flush foi disparado ou alegado; a matriz nao prova que exista
pagina suja, inode suja, bdi/wb ativo, thread flusher ou qualquer
contador no aparelho, e nao alega latencia de flush nem persistencia.

## Matriz (resumo; fonte executavel: `matriz.json`, 12 nos x 5 gates)

| No | Tipo | Teto | G0 | G1-G4 | Presenca |
|---|---|---|---|---|---|
| pagina-suja-conceito | pagina | desenho | desenho | desenho | null |
| inode-suja-conceito | inode | desenho | desenho | desenho | null |
| bdi-writeback-conceito | bdi | desenho | desenho | desenho | null |
| flusher-conceito | flusher | desenho | desenho | desenho | null |
| dirty-ratio-sysctl | sysctl | tbd | tbd | bloqueado | null |
| dirty-background-sysctl | sysctl | tbd | tbd | bloqueado | null |
| dirty-expire-writeback-sysctl | sysctl | tbd | tbd | bloqueado | null |
| paginas-sujas-vigentes | procfs | tbd | tbd | bloqueado | null |
| writeback-vigente | procfs | tbd | tbd | bloqueado | null |
| flusher-threads-vigentes | thread | tbd | tbd | bloqueado | null |
| flush-real | proibido | proibido | proibido | proibido | null |
| escrever-sysctl-vm-real | proibido | proibido | proibido | proibido | null |

Status: `proibido < bloqueado < tbd < desenho`; `ativo`/`presente` nao
existem no vocabulario. `desenho` e so a interface generica desenhada
(pagina suja como pagina modificada em cache, inode suja como inode
com dados/metadados pendentes, bdi-writeback como estrutura de
writeback por backing device e flusher como conceito de thread que
descarrega — nenhum numero de thread e afirmado como vigente) — nao
e presenca, nao e pagina suja enumerada e nao e flush concluido.
Nos `tbd` (sysctl dirty, paginas/writeback vigentes, flusher threads)
ficam `bloqueado` apos o G0: sem fonte primaria nao avancam por
analogia com outro SoC/distro, nem por presumir defaults do kernel.
`flush-real` e `escrever-sysctl-vm-real` sao `proibido` **em todos
os gates, inclusive G4** — em especial, nenhuma escrita em UFS nem
tuning de dirty nesta lane.

## Gates

G0 fonte primaria ou rota fechada (presenca segue null) -> G1 desenho
sem flip e sem flush real -> G2 desenho revisado offline, nenhum
flush afirmado -> G3 revisao offline HW0 -> G4 HW so com OK explicito
do Deivison; mesmo em G4 esta lane nao executa (`executar=false`),
quem executa e lane futura autorizada.

## Checker + fixtures

`writeback17_checker.py` (stdlib, fail-closed) reprova: qualquer
`presenca`/`config_presenca`/`valor_atual` nao-null,
`authorizes`/`flashable`/`executar`/`flush_alegado` != false,
`hw` != 0 (bool incluso), placar/lane/kernel/base divergentes,
`acoes_agora` nao vazia, gate fora de G0..G4 ou com flip/flush_real,
celula ausente/duplicada/orfa, campo extra, status fora do
vocabulario ou acima do teto ou fora do padrao exato do teto,
proibido fora de `proibido`, contrabando textual (flush/sync/fsync,
writeback, persistencia ou contadores alegados) e valor numerico de
limite dirty/contador/meminfo/thread/config alegado na evidencia.
Fixtures executaveis: 1 pass + 25 fail, mutacao unica cada, geradas
por `writeback17_gen.py`.

## Nao rodado

Hardware nenhum; zero flash/reboot/UFS/rodin; nenhum flush, sync,
fsync, leitura/escrita de sysctl/procfs do aparelho; QEMU nao rodado
(matriz/checker sao stdlib offline e QEMU nao provaria presenca no
rodin). Presenca segue null em todos os nos.
