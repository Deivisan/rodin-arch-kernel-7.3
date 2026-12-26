# w2-73-disp2 — sequência do painel: rails/reset/DCS/backlight (7.3, BLOCKED, HW0)

Lane offline de forma. **NAO-FLASHABLE, HW=0, `authorizes=false`,
verdict BLOCKED, sem push.** Zero flash/reboot/UFS/DL0/merge/delete/
force-push/escrita no rodin. Gates apply/checkpatch/dtc/dtbs_check/
QEMU/HW: `NAO-RODADO` (não rodados nesta lane — declarar PASS de
gate aqui é FAIL do checker).

## O que é e o que não é

Complementa a w1-73-disp (timing/link/DSC) sem repetir timing: aqui o
objeto é a *sequência* de power-on/off do painel rodin — rails, reset,
DCS sleep-out/display-on, init do vendor, TE e backlight — como ordem
parcial entre etapas. É um validador da *descrição* da sequência para
quando a extração real chegar. **Não** afirma nenhum rail, atraso,
comando ou ordem real do painel: a matriz canônica
(`lab/swarm/w2-73-disp2/matriz.json`) é `NAO_EXTRAIDO` com tudo null
e sem proveniência — null honesto, só 1220×2712 é conhecido. As
fixtures `EXTRAIDO` são sintéticas de forma (atrasos redondos), não
medição nem extração. Tetos (≤3 rails, atraso ≤5 s, total ≤20 s) e a
espera positiva em reset/sleep são política de sanidade do checker,
não dado do painel; se a extração real divergir (ex.: init antes do
sleep-out, TE depois do display-on), a lane é revisada com a fonte na
mão — nunca se força o dado a caber no checker.

## Travas do topo (fail-closed, sem exceção)

Mesmo uma sequência completa e coerente continua BLOCKED:
`verdict=BLOCKED`, `authorizes=false` (o inteiro `0` não passa),
`flashable=false`, `hw_executado=0`, os 6 gates `NAO-RODADO`.
Chave extra/faltando em qualquer nível (inclusive dentro de um passo),
float em qualquer lugar, bool onde vai int, chave JSON duplicada e
constante `NaN`/`Infinity` são FAIL. Schema/lane/kernel/painel
divergentes são FAIL.

## Estados

- `NAO_EXTRAIDO` — `te_habilitado`/`init_presente`/`rails`/
  `power_on`/`power_off`/totais e proveniência todos null. Dado solto
  aqui é FAIL.
- `EXTRAIDO` — tudo presente (parcial é FAIL nesta lane; modelagem
  parcial/fusão/quorum é das lanes disp posteriores).

## Ordem parcial e simetria (só forma)

Power-on, etapas obrigatórias: `reset_assert`, `reset_release`,
`dcs_sleep_out`, `dcs_display_on`, `backlight_on` (última); mais
`rail_1_on..rail_N_on` (N=`rails`, sem buraco) e, conforme as flags,
`dcs_init`/`dcs_te_on`. Restrições: cada rail antes do
`reset_release`; `reset_assert < reset_release < dcs_sleep_out <
dcs_display_on < backlight_on`; init e TE entre `reset_release` e
`dcs_display_on`. Etapa desconhecida ou duplicada é FAIL, e o número
de etapas tem de fechar com `rails` + flags.

Power-off é o espelho: `backlight_off` primeira, depois
(`dcs_te_off` se TE) `dcs_display_off < dcs_sleep_in <
reset_assert_off < rail_*_off`, com os mesmos N rails do power-on —
assimetria on/off é FAIL. As flags `te_habilitado`/`init_presente`
têm de casar com a presença das etapas nos dois sentidos.

Atrasos: `atraso_apos_us` inteiro ≥0 por passo; zero em
`reset_assert`/`dcs_sleep_out`/`dcs_sleep_in`/`reset_assert_off` é
incoerente como forma e é FAIL. `total_on_us`/`total_off_us` são a
soma exata dos atrasos, sem arredondar.

## Proveniência por fonte

Obrigatória sse há dado. Fontes que podem apresentar dado hoje:
`vendor` (`extracao_overlay`), `serie` (`extracao_serie`), `hw66`
(`medicao_hw66` — medido no 6.6, não transfere sozinho para 7.3).
`binding` é schema, nunca sequência; `datasheet` (ausente) e `hw73`
(HW=0) não apresentam dado. Método tem de casar com a fonte e
`sha256` é 64 hex minúsculo.

## Fixtures e testes

28 fixtures JSON de 1 linha em `lab/swarm/w2-73-disp2/fixtures/`
(≥12 exigidas): 4 pass de forma (null honesto; completo TE+init+
2 rails; mínimo sem TE/init 1 rail; hw66 3 rails TE sem init) e
24 fail, um motivo cada — travas do topo, gate inventado, null com
dado, parcial, backlight/init/sleep-out fora de ordem, TE flag×etapa
nos dois sentidos, rails com buraco e assimétricos, total errado,
atraso crítico zero, etapa duplicada/desconhecida, binding/datasheet
como fonte, sha inválido, float, chave extra em passo, painel errado.

Testes em `tests/test_swarm_w2_73_disp2.py`: matriz canônica,
pass/fail com trecho do motivo, contagem e órfãs, CLI (exit 0/1/2),
mutações fail-closed em memória (incl. ordem do power-off) e JSON
estrito. Rodar da raiz da árvore:
`python3 -m unittest tests.test_swarm_w2_73_disp2 -v` ou
`lab/swarm/w2-73-disp2/run.sh` para matriz + pass.
