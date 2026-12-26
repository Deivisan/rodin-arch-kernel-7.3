# w4-73-disp4 — fusão/quorum de fontes parciais DSI: timing/link/DSC (7.3, BLOCKED, HW=0)

Lane offline de forma, staging sem push. **NAO-FLASHABLE, HW=0,
`authorizes=false`, verdict BLOCKED, sem push.** Zero
flash/reboot/UFS/DL0/merge/delete/force-push/escrita no rodin. Gates
apply/checkpatch/dtc/dtbs_check/QEMU/HW: `NAO-RODADO` (não rodados
nesta lane — declarar PASS de gate aqui é FAIL do checker).
Ownership: `lab/swarm/w4-73-disp4/**`, `docs/swarm/w4-73-disp4.md`,
`tests/test_swarm_w4_73_disp4.py`.

## O que é e o que não é

A w1-73-disp validava a descrição DSI completa de uma fonte só
(parcial = FAIL) e deixou "modelagem parcial/fusão/quorum" para as
lanes disp posteriores; a w3-73-disp3 fez a fusão da *sequência*
(rails/reset/DCS/backlight). Esta lane faz a fusão do outro domínio —
timing/link/DSC: cada fonte apresenta uma observação **parcial**
(qualquer subconjunto não-vazio de `modo`/`te_presente`/`lanes`/`bpc`/
`dsc`/`timing`/`link`/`dsc_params`) e o checker **recalcula a fusão**:
o `resultado` declarado tem de ser exatamente o recalculado, campo a
campo. **Não** afirma modo, lane, timing nem DSC reais do painel: a
matriz canônica (`lab/swarm/w4-73-disp4/matriz.json`) é `SEM_FONTES`
com tudo null — null honesto, só 1220×2712 é conhecido — e as fixtures
com dado são sintéticas de forma (60 Hz redondo herdado da w1, não
medição nem extração). Quorum ≥2, teto de 20 Gbps/lane e razão DSC
≤3:1 são política de sanidade do checker herdada da w1, não dado do
painel; se a extração real divergir, a lane é revisada com a fonte na
mão — nunca se força o dado a caber.

## Travas do topo (fail-closed, sem exceção)

Mesmo um QUORUM completo e coerente continua BLOCKED:
`verdict=BLOCKED`, `authorizes=false` (o inteiro `0` não passa),
`flashable=false`, `hw_executado=0`, os 6 gates `NAO-RODADO`.
Chave extra/faltando em qualquer nível, float em qualquer lugar,
bool onde vai int, chave JSON duplicada e constante
`NaN`/`Infinity` são FAIL. Schema/lane/kernel/painel divergentes
são FAIL.

## Fusão (recalculada, nunca declarada por fé)

- **Quorum por campo**: campo só funde com ≥2 fontes independentes
  concordando exatamente; objetos `timing`/`link`/`dsc_params`
  comparam inteiros — porches trocados com o mesmo htotal são
  `timing` divergente, não fundem "metade de cada". Fonte única
  completa não funde nada (`PARCIAL`, tudo null): uma fonte só não
  vira verdade fundida.
- **Quorum não é maioria**: 2 contra 1 é `CONFLITO`, não vitória
  dos 2. Qualquer campo com ≥2 valores distintos não-null conflita.
  Conflito só passa declarado: estado `CONFLITO`, lista `conflitos`
  exata e **todos** os campos de dado null — conflito zera o
  resultado, não vaza verdade parcial. Conflito não declarado,
  maioria escondendo conflito e dado vazado em conflito são FAIL.
- **Conflito cruzado**: valores fundidos que, combinados, não fecham
  (`bandwidth`: lanes×timing×link; `bpp_x_bpc_dsc`: bpc×dsc×link)
  também são `CONFLITO` declarado — cada fonte estava coerente
  sozinha, a combinação é que não fecha. Com no máximo 3 fontes e
  quorum 2, cruzado de 2 campos (`modo_x_te`, `bpp_link_x_dsc`,
  `dsc_x_params`) é inalcançável sem contradição interna (2+2 votos
  em 3 fontes se sobrepõem numa fonte, que já daria FAIL); os
  alcançáveis são os de 3 campos, distribuindo os votos em pares
  entre as fontes. O checker checa todos mesmo assim — fail-closed
  não depende dessa contagem continuar valendo. Cruzado só é
  avaliado sem conflito de campo: com campo em conflito o resultado
  já zerou, e listar cruzado calculado sobre fusão parcial seria
  ruído, não diagnóstico.
- **Estados**: `SEM_FONTES` (nenhuma fonte, tudo null), `PARCIAL`
  (sem conflito, quorum incompleto — inclui `dsc=true` fundido sem
  `dsc_params` em quorum), `QUORUM` (modo/te/lanes/bpc/dsc/timing/
  link fundidos, mais `dsc_params` sse `dsc=true`; com `dsc=false`
  os params são null — ainda BLOCKED/NAO-FLASHABLE), `CONFLITO`
  (declarado).
- **Independência**: mesma fonte duas vezes ou mesmo `sha256` em
  duas fontes é FAIL (quorum falso com o mesmo artefato).
  Contradição dentro da própria fonte (ex.: `video` com
  `te_presente=true`, `dsc_params` sem `dsc=true` na mesma fonte,
  pixel_clock que não fecha o millihz exato, chunk DSC errado) é
  FAIL da fonte, não `CONFLITO` entre fontes. Regra cruzada dentro
  da fonte só entra quando todos os campos que ela lê estão
  presentes: parcial não inventa o campo que falta.
- **Fontes**: `vendor`/`serie`/`hw66` podem apresentar parcial hoje
  (método tem de casar, `sha256` 64 hex minúsculo); `binding` é
  schema, nunca timing; `datasheet` (ausente) e `hw73` (HW=0) não
  apresentam dado. Observação parcial vazia (tudo null) é FAIL.
  A aritmética interna de cada objeto presente é a da w1: millihz
  exato sem arredondar, sync zero proibido, `slice_count =
  ceil(1220/slice_width)`, `chunk_size_bytes =
  ceil(slice_width*bpp_x16/128)`, lanes 1..4, bpc ∈ {8, 10}.

## Fixtures e testes

36 fixtures JSON de 1 linha em `lab/swarm/w4-73-disp4/fixtures/`
(≥12 exigidas): 10 pass de forma (null honesto; 1 fonte completa sem
fundir; escalares em quorum com timing de 1 fonte; QUORUM completo
sem DSC e com DSC, ambos de fontes complementares que sozinhas não
fecham; conflito de modo, de timing-objeto e maioria 2×1 declarados;
conflitos cruzados de bandwidth e de bpp declarados) e 26 fail, um
motivo cada — travas do topo, gate inventado, quorum inventado de
1 fonte, maioria escondendo conflito, conflito não declarado, dado
vazado em conflito, estado QUORUM precoce, resultado com valor
errado, sha/fonte duplicados, binding/hw73 como fonte, parcial
vazio, contradição dentro da fonte, pixel_clock que não fecha,
dsc_params sem dsc, chunk errado, lanes fora de faixa, método/sha
inválidos, chave extra, float, painel errado.

Testes em `tests/test_swarm_w4_73_disp4.py` (17 métodos): matriz
canônica, pass/fail, contagem e órfãs, fonte única, QUORUM mas
BLOCKED (com/sem DSC), fontes complementares, maioria, conflito
zerando, cruzados de 3 campos, timing-objeto, dsc sem params em
quorum, mutações das travas e de quorum falso, JSON estrito,
CLI (exit 0/1/2) e doc. Rodar da raiz da árvore:
`python3 -m unittest tests.test_swarm_w4_73_disp4 -v` ou
`lab/swarm/w4-73-disp4/run.sh` para matriz + pass.
