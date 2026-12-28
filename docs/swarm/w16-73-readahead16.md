# w16-73-readahead16 — readahead: desenho, presenca null, sem janela alegada (7.3)

> **Registro histórico (superseded):** o placar citado neste arquivo, 54/190 stale, é da época da lane; o vigente é **85,26% @04c4667 (162/190 @04c4667)**, teto 88,95% @04c4667, HW=0 — ver `docs/GATES-E-PLACAR.md`.

Lane `w16-73-readahead16`, kernel 7.3 rodin, base `c4193a4`, placar 54/190.
**NAO-FLASHABLE, HW=0, `authorizes=false`, `executar=false`,
`janela_alegada=false`.** Travas: zero flash/reboot/escrita
UFS/rodin, zero escrita em sysfs (`read_ahead_kb`), zero disparo de
leitura antecipada (fadvise/`readahead()` real ou leitura para aquecer
cache), zero merge/delete/force/push nesta lane.

Eixo: readahead como **desenho de presenca null**. Nenhuma presenca e
afirmada: `presenca`, `config_presenca` e `valor_atual` de todo no
sao `null` (nao medidos) — janela vigente no aparelho, valor em sysfs
por dispositivo de bloco, `ra_pages`, uso vigente de dicas fadvise,
contadores e tracepoints seguem desconhecidos ate fonte primaria.
Nenhuma janela foi lida, alterada ou alegada; a matriz nao prova que
exista janela configurada, leitura antecipada ocorrendo, acerto de
cache ou qualquer valor no aparelho.

## Matriz (resumo; fonte executavel: `matriz.json`, 14 nos x 5 gates)

| No | Tipo | Teto | G0 | G1-G4 | Presenca |
|---|---|---|---|---|---|
| readahead-janela-conceito | janela | desenho | desenho | desenho | null |
| acesso-sequencial | padrao-acesso | desenho | desenho | desenho | null |
| acesso-aleatorio | padrao-acesso | desenho | desenho | desenho | null |
| estado-readahead-arquivo | estado | desenho | desenho | desenho | null |
| fadvise-dicas | dica | desenho | desenho | desenho | null |
| backing-dev-readahead | bdi | desenho | desenho | desenho | null |
| janela-vigente-rodin | janela | tbd | tbd | bloqueado | null |
| sysfs-read-ahead-kb | sysfs | tbd | tbd | bloqueado | null |
| ra-pages-valor | valor | tbd | tbd | bloqueado | null |
| fadvise-uso-vigente | uso | tbd | tbd | bloqueado | null |
| contador-readahead | contador | tbd | tbd | bloqueado | null |
| trace-readahead | tracepoint | tbd | tbd | bloqueado | null |
| alterar-janela-real | proibido | proibido | proibido | proibido | null |
| disparar-readahead-real | proibido | proibido | proibido | proibido | null |

Status: `proibido < bloqueado < tbd < desenho`; `ativo`/`presente` nao
existem no vocabulario. `desenho` e so a interface generica desenhada
(janela como conceito, padroes sequencial/aleatorio, estado por
arquivo, dicas fadvise e backing-dev como conceito) — nao e presenca,
nao e janela vigente e nao e leitura antecipada ocorrida. Nos `tbd`
(janela vigente, sysfs, `ra_pages`, uso fadvise, contador, trace)
ficam `bloqueado` apos o G0: sem fonte primaria nao avancam por
analogia com outro SoC/distro. `alterar-janela-real` e
`disparar-readahead-real` sao `proibido` **em todos os gates,
inclusive G4**.

## Gates

G0 fonte primaria ou rota fechada (presenca segue null) -> G1 desenho
sem flip e sem alterar janela -> G2 desenho revisado offline, nenhuma
janela afirmada -> G3 revisao offline HW0 -> G4 HW so com OK explicito
do Deivison; mesmo em G4 esta lane nao executa (`executar=false`),
quem executa e lane futura autorizada.

## Checker + fixtures

`readahead16_checker.py` (stdlib, fail-closed) reprova: qualquer
`presenca`/`config_presenca`/`valor_atual` nao-null,
`authorizes`/`flashable`/`executar`/`janela_alegada` != false,
`hw` != 0 (bool incluso), placar/lane/kernel/base divergentes,
`acoes_agora` nao vazia, gate fora de G0..G4 ou com
flip/alterar_janela, celula ausente/duplicada/orfa, campo extra,
status fora do vocabulario ou acima do teto ou fora do padrao exato
do teto, proibido fora de `proibido`, contrabando textual (janela/
leitura antecipada/cache alegados) e valor numerico de
janela/sysfs/config/contador alegado na evidencia. Fixtures
executaveis: 1 pass + 24 fail, mutacao unica cada, geradas por
`readahead16_gen.py`.

## Nao rodado

Hardware nenhum; zero flash/reboot/UFS/rodin; nenhuma leitura ou
escrita de sysfs do aparelho, nenhum fadvise/`readahead()` real,
nenhuma leitura para aquecer cache; QEMU nao rodado (matriz/checker
sao stdlib offline e QEMU nao provaria presenca no rodin). Presenca
segue null em todos os nos.
