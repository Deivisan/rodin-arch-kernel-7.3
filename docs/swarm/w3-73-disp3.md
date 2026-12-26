# w3-73-disp3 — fusão/quorum de fontes parciais da sequência (7.3, BLOCKED, HW=0)

Lane offline de forma, staging sem push. **NAO-FLASHABLE, HW=0,
`authorizes=false`, verdict BLOCKED, sem push.** Zero
flash/reboot/UFS/DL0/merge/delete/force-push/escrita no rodin. Gates
apply/checkpatch/dtc/dtbs_check/QEMU/HW: `NAO-RODADO` (não rodados
nesta lane — declarar PASS de gate aqui é FAIL do checker).
Ownership: `lab/swarm/w3-73-disp3/**`, `docs/swarm/w3-73-disp3.md`,
`tests/test_swarm_w3_73_disp3.py`.

## O que é e o que não é

A w2-73-disp2 validava a sequência completa de uma fonte só e deixou
"modelagem parcial/fusão/quorum" para as lanes disp posteriores — é
esta. Cada fonte apresenta uma observação **parcial** (flags
`te_habilitado`/`init_presente`, `rails`, ordem relativa
`ordem_on`/`ordem_off`; sem atrasos, que seguem da disp2) e o checker
**recalcula a fusão**: o `resultado` declarado tem de ser exatamente o
recalculado. **Não** afirma flag, rail nem ordem real do painel: a
matriz canônica (`lab/swarm/w3-73-disp3/matriz.json`) é `SEM_FONTES`
com tudo null — null honesto, só 1220×2712 é conhecido — e as
fixtures com dado são sintéticas de forma. Quorum ≥2, teto de 3
rails e a ordem parcial herdada da disp2 são política de sanidade do
checker, não dado do painel; se a extração real divergir, a lane é
revisada com a fonte na mão — nunca se força o dado a caber.

## Travas do topo (fail-closed, sem exceção)

Mesmo um QUORUM completo e coerente continua BLOCKED:
`verdict=BLOCKED`, `authorizes=false` (o inteiro `0` não passa),
`flashable=false`, `hw_executado=0`, os 6 gates `NAO-RODADO`.
Chave extra/faltando em qualquer nível, float em qualquer lugar,
bool onde vai int, chave JSON duplicada e constante
`NaN`/`Infinity` são FAIL. Schema/lane/kernel/painel divergentes
são FAIL.

## Fusão (recalculada, nunca declarada por fé)

- **Quorum por campo**: escalar só funde com ≥2 fontes independentes
  concordando; fonte única completa não funde nada (`PARCIAL`, tudo
  null) — uma fonte só não vira verdade fundida.
- **Quorum não é maioria**: 2 contra 1 é `CONFLITO`, não vitória
  dos 2. Conflito entre fontes (escalar divergente, ciclo na ordem
  fundida, flag×etapa ou rails×etapa entre fontes) só passa
  declarado: estado `CONFLITO`, lista `conflitos` exata e **todos**
  os campos de dado null — conflito zera o resultado, não vaza
  verdade parcial. Conflito não declarado e dado vazado em conflito
  são FAIL.
- **Ordem fundida**: só vira lista com ≥2 fontes apresentando a
  ordem, união das precedências (com fechamento transitivo via
  etapas comuns) determinando ordem total, e união completa
  casando com te/init/rails em quorum (obrigatórias + opcionais +
  rails exatos). Ordens complementares de duas fontes podem fechar
  a sequência; ordem incompleta ou com etapas incomparáveis fica
  null (`PARCIAL`) — nunca chute de ordem.
- **Estados**: `SEM_FONTES` (nenhuma fonte, tudo null), `PARCIAL`
  (sem conflito, quorum incompleto), `QUORUM` (todos os campos
  fundidos — ainda BLOCKED/NAO-FLASHABLE), `CONFLITO` (declarado).
- **Independência**: mesma fonte duas vezes ou mesmo `sha256` em
  duas fontes é FAIL (quorum falso com o mesmo artefato).
  Contradição dentro da própria fonte (ex.: `te=false` com etapa TE
  na própria ordem) é FAIL da fonte, não `CONFLITO`.
- **Fontes**: `vendor`/`serie`/`hw66` podem apresentar parcial hoje
  (método tem de casar, `sha256` 64 hex minúsculo); `binding` é
  schema, nunca sequência; `datasheet` (ausente) e `hw73` (HW=0)
  não apresentam dado. Observação parcial vazia (tudo null) é FAIL.
  Cada ordem parcial respeita a ordem parcial da disp2 entre as
  etapas presentes (backlight por último no on, primeiro no off).

## Fixtures e testes

33 fixtures JSON de 1 linha em `lab/swarm/w3-73-disp3/fixtures/`
(≥12 exigidas): 9 pass de forma (null honesto; 1 fonte completa sem
fundir; escalares em quorum com ordem de 1 fonte; ordens
complementares fechando QUORUM; QUORUM completo; conflito TE, ciclo
init×TE, rails cruzado e maioria 2×1 — todos declarados) e 24 fail,
um motivo cada — travas do topo, gate inventado, quorum inventado
de 1 fonte, maioria escondendo conflito, conflito não declarado,
dado vazado em conflito, sha/fonte duplicados, binding/hw73 como
fonte, backlight fora de lugar, etapa desconhecida, parcial vazio,
chave extra, float, painel errado, resultado/ordem fundida errados,
método/sha inválidos, contradição dentro da fonte.

Testes em `tests/test_swarm_w3_73_disp3.py` (15 métodos): matriz
canônica, pass/fail, contagem e órfãs, fonte única, QUORUM mas
BLOCKED, ordens complementares, maioria, conflito zerando, ordem
incomparável, mutações das travas e de quorum falso, JSON estrito,
CLI (exit 0/1/2) e doc. Rodar da raiz da árvore:
`python3 -m unittest tests.test_swarm_w3_73_disp3 -v` ou
`lab/swarm/w3-73-disp3/run.sh` para matriz + pass.
