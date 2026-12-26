# w5-73-disp5 — composição DRM: planos/formatos/FB primário (7.3, BLOCKED, HW=0)

Lane offline de forma, staging sem push. **NAO-FLASHABLE, HW=0,
`authorizes=false`, verdict BLOCKED, sem push.** Zero
flash/reboot/UFS/DL0/merge/delete/force-push/escrita no rodin. Gates
apply/checkpatch/dtc/dtbs_check/QEMU/HW: `NAO-RODADO` (não rodados
nesta lane — declarar PASS de gate aqui é FAIL do checker).
Ownership: `lab/swarm/w5-73-disp5/**`, `docs/swarm/w5-73-disp5.md`,
`tests/test_swarm_w5_73_disp5.py`.

## Eixo novo

w1-73-disp/w4-73-disp4 cobrem timing/link/DSC (descrição de uma fonte
e fusão/quorum); w2-73-disp2/w3-73-disp3 cobrem a sequência do painel
(rails/reset/DCS/backlight, descrição e fusão). Esta lane cobre o
terceiro domínio, ainda sem checker: a **composição** — planos DRM
(primary/overlay/cursor), formatos packed, zpos, rotações suportadas,
faixa de escala e a aritmética exata do framebuffer primário. Timing
e DSC não entram e não são inferidos daqui: seguem null nas lanes
deles até a extração real.

É um validador da *descrição* da composição para quando a extração
real chegar. **Não** afirma plano, formato, rotação nem escala reais:
a matriz canônica (`lab/swarm/w5-73-disp5/matriz.json`) é
`NAO_EXTRAIDO` com composição/proveniência null — null honesto, só
1220×2712 é conhecido — e as fixtures `EXTRAIDO` são sintéticas de
forma. Catálogo de formatos, tetos (≤8 planos, cursor ≤256×256,
escala 250..4000 milli, FB ≤256 MiB, alinhamento ≤4096), primary sem
escala, cursor no topo do zpos e listas em ordem canônica crescente
são política de sanidade do checker, não dado do painel; se a
extração real divergir, a lane é revisada com a fonte na mão — nunca
se força o dado a caber no checker.

## Travas do topo (fail-closed, sem exceção)

Mesmo uma composição completa e coerente continua BLOCKED:
`verdict=BLOCKED`, `authorizes=false` (o inteiro `0` não passa),
`flashable=false`, `hw_executado=0`, os 6 gates `NAO-RODADO`.
Chave extra/faltando em qualquer nível (inclusive dentro de um
plano), float em qualquer lugar, bool onde vai int, chave JSON
duplicada e constante `NaN`/`Infinity` são FAIL.
Schema/lane/kernel/painel divergentes são FAIL.

## Estados

- `NAO_EXTRAIDO` — `composicao` e `proveniencia` null. Dado solto
  aqui é FAIL.
- `EXTRAIDO` — ambos presentes (parcial é FAIL nesta lane; fusão de
  fontes parciais de composição é lane posterior, se houver).

## Composição (só forma, aritmética exata)

- Planos: 1..8, `total_planos` = contagem real, `id`/`nome` únicos,
  exatamente 1 `primary`, no máximo 1 `cursor`, `zpos` exatamente
  `0..N-1` sem buraco/duplicado e cursor (se houver) no topo.
- Formatos: catálogo packed fechado `AB30`/`AR24` (4 B/px, alpha),
  `XR24` (4), `BG24` (3), `RG16` (2) — planar/YUV fora de propósito,
  porque stride de plano único não descreve chroma subsampled sem
  inventar regra. Lista não-vazia, sem duplicado, ordem canônica;
  cursor exige ao menos um formato com alpha.
- Rotações por plano: subconjunto canônico de {0, 90, 180, 270};
  `rotacao_painel` tem de estar nas rotações do primary.
- Escala em milli (1000 = 1:1): faixa dentro de 250..4000, contendo
  1000; primary é 1000..1000 (sem escala nesta lane).
- FB primário: dimensões derivadas do painel — 1220×2712, ou
  2712×1220 com rotação 90/270 (eixos trocados) — formato presente
  nos formatos do primary, primary cobrindo as dimensões do FB,
  `alinhamento_bytes` potência de 2 e
  `stride_bytes = align_up(largura × bytes_por_pixel, alinhamento)`,
  `tamanho_bytes = stride_bytes × altura`, sem arredondar.

## Proveniência por fonte

Obrigatória sse há dado. Fontes que podem apresentar dado hoje:
`vendor` (`extracao_overlay`), `serie` (`extracao_serie`), `hw66`
(`medicao_hw66` — observado no 6.6, não transfere sozinho para 7.3).
`binding` é schema, nunca composição; `datasheet` (ausente) e `hw73`
(HW=0) não apresentam dado. Método tem de casar com a fonte e
`sha256` é 64 hex minúsculo.

## Fixtures e testes

44 fixtures JSON de 1 linha em `lab/swarm/w5-73-disp5/fixtures/`
(≥12 exigidas): 6 pass de forma (null honesto; primary apenas XR24;
primary+overlay+cursor; rotação 90 com BG24 e alinhamento; RG16 via
série; AB30+cursor via hw66) e 38 fail, um motivo cada — travas do
topo, gate inventado, null com dado, parcial, binding/hw73 como
fonte, método/sha inválidos, dois/sem primary, dois cursor, zpos com
buraco/duplicado, cursor fora do topo/sem alpha/grande demais,
formato desconhecido/fora de ordem, stride/tamanho errados,
alinhamento não-potência-de-2, formato do FB fora do primary,
rotação sem suporte do primary, FB sem trocar eixos em 90°, primary
com escala, escala sem 1:1, primary não cobrindo o FB,
`total_planos` errado, id/nome duplicados, chave extra em plano,
float, painel errado.

Testes em `tests/test_swarm_w5_73_disp5.py`: matriz canônica,
pass/fail, contagem e órfãs, EXTRAIDO mas BLOCKED, stride/tamanho
recalculados, troca de eixos em rotação, zpos/cursor, mutações das
travas, JSON estrito, CLI (exit 0/1/2) e doc. Rodar da raiz da
árvore: `python3 -m unittest tests.test_swarm_w5_73_disp5 -v` ou
`lab/swarm/w5-73-disp5/run.sh` para matriz + pass.
