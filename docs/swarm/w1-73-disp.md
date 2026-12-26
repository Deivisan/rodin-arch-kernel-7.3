# w1-73-disp — Display/DSI: checker fail-closed (7.3, BLOCKED, HW0)

Lane offline de forma. **NAO-FLASHABLE, HW=0, `authorizes=false`,
verdict BLOCKED, sem push.** Zero flash/reboot/UFS/DL0/merge/delete/
force-push/escrita no rodin. Gates apply/checkpatch/dtc/dtbs_check/
QEMU/HW: `NAO-RODADO` (não rodados nesta lane — declarar PASS de
gate aqui é FAIL do checker).

## O que é e o que não é

É um validador da *descrição* DSI do painel rodin (1220×2712, único
dado conhecido) para quando a extração real chegar: timing, link,
DSC e proveniência têm de fechar aritmeticamente ou o documento é
rejeitado. **Não** afirma nenhum timing/modo/lane do painel: a matriz
canônica (`lab/swarm/w1-73-disp/matriz.json`) é `NAO_EXTRAIDO` com
todos os campos DSI null e sem proveniência — null honesto. As
fixtures `EXTRAIDO` são sintéticas de forma (60 Hz redondo), não
medição nem extração.

## Travas do topo (fail-closed, sem exceção)

Mesmo um documento completo e consistente continua BLOCKED:
`verdict=BLOCKED`, `authorizes=false` (o inteiro `0` não passa),
`flashable=false`, `hw_executado=0`, os 6 gates `NAO-RODADO`.
Chave extra/faltando em qualquer nível, float em qualquer lugar,
bool onde vai int, chave JSON duplicada e constante `NaN`/`Infinity`
são FAIL. Schema/lane/kernel/painel divergentes são FAIL.

## Estados

- `NAO_EXTRAIDO` — modo/TE/lanes/bpc/dsc/timing/link/dsc_params e
  proveniência todos null. Dado solto aqui é FAIL.
- `EXTRAIDO` — tudo presente (parcial é FAIL nesta lane; modelagem
  parcial/fusão/quorum é das lanes disp posteriores). `dsc_params`
  presente sse `dsc=true`.

## Aritmética exata (só forma)

- Totais: `htotal=1220+hfp+hbp+hsync`, `vtotal=2712+vfp+vbp+vsync`;
  porch zero é legítimo, sync zero não.
- Refresh em millihz exato: `pixel_clock_hz*1000 = htotal*vtotal*
  refresh_millihz`, refresh em 1000..240000 (sem arredondar).
- Link: lanes 1..4, bpc ∈ {8,10}, teto de sanidade 20 Gbps/lane
  (política do checker, não dado do painel) e bandwidth exato
  `lane_rate_bps*lanes*16 ≥ pixel_clock_hz*bpp_x16`.
- Sem DSC: `bpp_x16 = bpc*48`. Com DSC: razão ≤3:1
  (`bpp_x16 ≥ bpc*16`), compressão de verdade (`bpp_x16 < bpc*48`),
  `slice_count = ceil(1220/slice_width)`,
  `chunk_size_bytes = ceil(slice_width*bpp_x16/128)`, bpp do DSC =
  bpp do link.
- TE×modo: `command` exige `te_presente=true`; `video` com TE é
  inconsistente nesta lane.

## Proveniência por fonte

Obrigatória sse há dado. Fontes que podem apresentar dado hoje:
`vendor` (`extracao_overlay`), `serie` (`extracao_serie`), `hw66`
(`medicao_hw66` — medido no 6.6, não transfere sozinho para 7.3).
`binding` é schema, nunca timing; `datasheet` (ausente) e `hw73`
(HW=0) não apresentam dado. Método tem de casar com a fonte e
`sha256` é 64 hex minúsculo.

## Fixtures e testes

24 fixtures JSON de 1 linha em `lab/swarm/w1-73-disp/fixtures/`
(≥12 exigidas): 4 pass de forma (null honesto; video sem DSC; video
com DSC; command+TE via série) e 20 fail, um motivo cada — travas do
topo, gate inventado, null com dado, parcial, pclk/bandwidth que não
fecham, lanes fora de faixa, TE inconsistente, DSC sem/com parâmetros
errados, chunk, razão >3:1, binding/datasheet como fonte, sha
inválido, float, chave extra, painel errado.

Testes em `tests/test_swarm_w1_73_disp.py`: matriz canônica, pass/fail
com trecho do motivo, contagem e órfãs, CLI (exit 0/1/2), mutações
fail-closed em memória e JSON estrito. Rodar da raiz da árvore:
`python3 -m unittest tests.test_swarm_w1_73_disp -v` ou
`lab/swarm/w1-73-disp/run.sh` para matriz + pass.
