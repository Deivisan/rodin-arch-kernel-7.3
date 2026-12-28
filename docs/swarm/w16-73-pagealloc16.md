# w16-73-pagealloc16 — page allocator: desenho, presenca null, sem watermark alegado (7.3)

> **Registro histórico (superseded):** o placar citado neste arquivo, 54/190 stale, é da época da lane; o vigente é **85,26% @04c4667 (162/190 @04c4667)**, teto 88,95% @04c4667, HW=0 — ver `docs/GATES-E-PLACAR.md`.

Lane `w16-73-pagealloc16`, kernel 7.3 rodin, base `4a2a9ed`, placar 54/190.
**NAO-FLASHABLE, HW=0, `authorizes=false`, `executar=false`,
`watermark_medido_alegado=false`.** Travas: zero flash/reboot/escrita
UFS/rodin, zero escrita em sysctl de watermark, zero alocacao forcada,
zero merge/delete/force/push nesta lane.

Eixo: page allocator como **desenho de presenca null**. Nenhuma
presenca e afirmada: `presenca`, `config_presenca` e `valor_atual` de
todo no sao `null` (nao medidos) — watermarks por zona, sysctls de
min-free e scale-factor, daemon kswapd, listas per-cpu (PCP) e
contadores zoneinfo/vmstat seguem desconhecidos ate fonte primaria.
Nenhum watermark vigente foi lido ou alegado; a matriz nao prova qual
o limiar min/low/high de qualquer zona, se o kswapd roda, quantas
paginas livres existem ou qualquer valor vigente no aparelho.

## Matriz (resumo; fonte executavel: `matriz.json`, 12 nos x 5 gates)

| No | Tipo | Teto | G0 | G1-G4 | Presenca |
|---|---|---|---|---|---|
| buddy-allocator | mm | desenho | desenho | desenho | null |
| free-area-ordens | free-list | desenho | desenho | desenho | null |
| migratetype-fallback | migratetype | desenho | desenho | desenho | null |
| allocpages-gfp | alocacao | desenho | desenho | desenho | null |
| watermarks-zona | watermark | tbd | tbd | bloqueado | null |
| min-free-kbytes-sysctl | sysctl | tbd | tbd | bloqueado | null |
| watermark-scale-factor-sysctl | sysctl | tbd | tbd | bloqueado | null |
| kswapd | daemon | tbd | tbd | bloqueado | null |
| pcp-percpu-pages | per-cpu | tbd | tbd | bloqueado | null |
| zoneinfo-vmstat-contadores | procfs | tbd | tbd | bloqueado | null |
| escrever-watermark-real | proibido | proibido | proibido | proibido | null |
| forcar-alocacao-real | proibido | proibido | proibido | proibido | null |

Status: `proibido < bloqueado < tbd < desenho`; `ativo`/`presente` nao
existem no vocabulario. `desenho` e so a interface generica desenhada
(buddy allocator, free_area por ordem, fallback de migratetype e o
caminho alloc_pages/GFP como conceito) — nao e presenca, nao e daemon
rodando e nao e limiar vigente. Nos `tbd` (watermarks, sysctls,
kswapd, PCP, contadores) ficam `bloqueado` apos o G0: sem fonte
primaria nao avancam por analogia com outro SoC/distro.
`escrever-watermark-real` e `forcar-alocacao-real` sao `proibido`
**em todos os gates, inclusive G4**.

## Gates

G0 fonte primaria ou rota fechada (presenca segue null) -> G1 desenho
sem flip e sem alocar -> G2 desenho revisado offline, nenhum valor
afirmado -> G3 revisao offline HW0 -> G4 HW so com OK explicito do
Deivison; mesmo em G4 esta lane nao executa (`executar=false`), quem
executa e lane futura autorizada.

## Checker + fixtures

`pagealloc16_checker.py` (stdlib, fail-closed) reprova: qualquer
`presenca`/`config_presenca`/`valor_atual` nao-null,
`authorizes`/`flashable`/`executar`/`watermark_medido_alegado` !=
false, `hw` != 0 (bool incluso), placar/lane/kernel/base divergentes,
`acoes_agora` nao vazia, gate fora de G0..G4 ou com flip/alocar,
celula ausente/duplicada/orfa, campo extra, status fora do
vocabulario ou acima do teto ou fora do padrao exato do teto,
proibido fora de `proibido`, contrabando textual (watermark/kswapd/
presenca alegados) e valor numerico de sysctl/watermark/config/
contador alegado na evidencia. Fixtures executaveis: 1 pass + 22
fail, mutacao unica cada, geradas por `pagealloc16_gen.py`.

## Nao rodado

Hardware nenhum; zero flash/reboot/UFS/rodin; nenhuma leitura ou
escrita de sysctl/procfs/vmstat do aparelho, nenhuma alocacao
forcada; QEMU nao rodado (matriz/checker sao stdlib offline e QEMU
nao provaria presenca no rodin). Presenca segue null em todos os nos.
