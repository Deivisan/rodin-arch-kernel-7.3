# w13-73-overlay13 — desenho dtbo null honesto: checker fail-closed (7.3, BLOCKED, HW0)

Lane offline de forma. **NAO-FLASHABLE, HW=0, `authorizes=false`,
verdict BLOCKED, sem push.** Zero flash/reboot/UFS/escrita em
partição dtbo/merge/delete/force-push/escrita no rodin. Gates
apply/checkpatch/dtc/dtbs_check/QEMU/HW: `NAO-RODADO` (não rodados
nesta lane — declarar PASS de gate aqui é FAIL do checker).

## Eixo novo vs overlay anteriores

Lidos só os `docs/swarm/w*-73-overlay*.md` do repo 7.3: o
`w1-73-overlay` valida **um** dtbo extraído (FDT, fragments,
fixups, proveniência) e o `w8-73-overlay8` valida a **composição**
de vários dtbo sobre a mesma base. Ambos pressupõem dado extraído.
Ninguém validou a etapa anterior: o **desenho** do dtbo antes de
existir extração — que é onde número plausível entra disfarçado de
planejamento (tamanho de partição "provável", compatible "óbvio",
quantidade de overlays "esperada") e depois vira premissa das
lanes seguintes sem nunca ter sido medido.

Esta lane é o gate dessa etapa: o desenho existe como registro de
slots, mas **todo valor é obrigatoriamente null** (null honesto).
O que o desenho afirma hoje é só, por slot: por que está null
(`motivo`), que evidência falta (`evidencia_faltante`) e o que
desbloqueia (`desbloqueio`) — enums fechados e compatíveis por
slot, sem texto livre onde afirmação inventada se esconda. Valor
preenchido, placeholder (`""`, `"tbd"`, `0`, `false`, `[]`) e
proveniência não-nula sem dado são FAIL. Preencher slot é trabalho
de lane futura, com extração/datasheet/HW e proveniência — não
desta.

## Slots do desenho (12, ordem canônica)

`base_dtb_arquivo`, `base_dtb_sha256`, `compatible_base`,
`particao_dtbo_tamanho_bytes`, `particao_dtbo_alinhamento_bytes`,
`quantidade_overlays`, `alvos_fragmentos`, `simbolos_fixups`,
`ordem_aplicacao`, `estrategia_rollback`, `criterio_aceite_hw`,
`fonte_extracao` — registro em `overlay13_slots.py`, com motivos/
evidências/desbloqueios permitidos por slot (ex.: `criterio_aceite_hw`
só aceita `sem_hw73`/`medicao_hw73`; motivo genérico ou de outro
slot é FAIL). Slot faltando, extra, duplicado ou fora de ordem é
FAIL: slot omitido em silêncio é desenho que finge não ter a
pergunta.

## Contabilidade (ledger)

`resumo` é recalculado dos slots (`overlay13_ledger.py`) e tem de
bater exatamente: 12 total, 12 null, 0 preenchidos, 12 com motivo.
Resumo que mente, bool/float/str em contagem e chave extra são
FAIL — é pelo resumo que um valor inventado entraria sem aparecer
num slot.

## Travas do topo (fail-closed, sem exceção)

Mesmo o desenho null completo e consistente continua BLOCKED:
`verdict=BLOCKED`, `authorizes=false` (o inteiro `0` e a string
`"false"` não passam), `flashable=false`, `hw_executado=0` (int),
os 6 gates `NAO-RODADO`, `estado=NULO_HONESTO` (desenho proposto
exige evidência, logo não é estado desta lane). Chave extra/
faltando em qualquer nível, float em qualquer lugar, chave JSON
duplicada e constante `NaN`/`Infinity` são FAIL. Schema/lane/
kernel divergentes são FAIL.

## Fixtures e testes

36 fixtures JSON de 1 linha em `lab/swarm/w13-73-overlay13/fixtures/`
(≥12 exigidas), com `manifest.json` (pass + trecho do motivo de
cada fail): 4 pass (matriz canônica e 3 rotações válidas de
motivo/evidência/desbloqueio, sempre null) e 32 fail, um motivo
cada — travas do topo, gate PASS inventado/faltando, valor
inventado (tamanho, compatible, quantidade), placeholders
(`""`/`"tbd"`/`0`/`false`/`[]`), slot faltando/extra/fora de
ordem, motivo genérico/incompatível, evidência/desbloqueio
incompatíveis, resumo mentiroso/bool, proveniência inventada,
chave extra, float, estado proposto, kernel/schema divergentes.

Testes em `tests/test_swarm_w13_73_overlay13.py` (13): matriz
canônica, pass/fail com trecho do motivo, órfãs, registro de
slots, ledger, mutações (preencher qualquer slot, travas, gate
PASS), JSON estrito, CLI (exit 0/1/2), módulos prefixados
`overlay13_` e scan da lane sem vazamento. Rodar da raiz da
árvore: `python3 -m unittest tests.test_swarm_w13_73_overlay13 -v`
ou `lab/swarm/w13-73-overlay13/run.sh` para matriz + pass.
