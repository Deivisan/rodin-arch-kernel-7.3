# Gates e placar — kernel 7.3 rodin (MT6899)

> **NAO-FLASHABLE.** Hardware **0/190**, `HW=0`, `ENABLE_ALLOWED=0`.
> Este documento consolida os gates G0–G5 e o método do placar de
> 190 células. Ele não autoriza flash, reboot de teste, troca de slot,
> escrita em UFS/GPT/partições nem playback DL0/FS19xx. Qualquer ação
> dessas exige os gates fechados **e** OK explícito do Deivison
> nomeando a ação.

Fontes consolidadas: [README](../README.md),
[gates G0–G5 — checker único](gates-g0-g5-checker-unico.md),
[metodologia 7.3](metodologia-73.md), [roadmap](roadmap.md) e
[régua única de toque](regua-toque-unica.md).

## Números auditados (auditoria @04c4667; checkpoint vigente 28/12/2026)

| Número | Rótulo | SHA / estado |
|---|---|---|
| 162/190 @04c4667 = **85,26% @04c4667** | **placar real offline auditado** (162 provada / 24 parcial / 4 não) | @04c4667, CI 7/7 verde no mesmo SHA |
| 166/190 @04c4667 = **87,37% @04c4667** | teto defensável offline sem hardware (169/190 @04c4667 = 88,95% @04c4667 **não ratificado**: 3 células doc do lote A falham a regra 2) | @04c4667 |
| 166/190 @fd71307 = **87,37%** | **placar real offline auditado** (reauditoria nao-autor 29/12/2026: clocks:binding, suspend:binding, suspend:build, gps-connsys:build PASS executados na D8; build=compile-only fail-closed, HW 0) | @fd71307, CI 8/8 + kernel-d8 run 52636540475 success |
| hardware **0/190** | **NAO-FLASHABLE** — nada provado no aparelho | estado atual |

Checkpoint vigente: `7ad134b` (28/12/2026), CI 7/7 verde no mesmo
SHA, release `checkpoint-2026-12-28` (prerelease). Os números
acima seguem rotulados @04c4667 até a re-auditoria de transferência
ser registrada; a tag `checkpoint-2026-12-27` não existe mais.

- O placar de 85,26% @04c4667 veio de re-auditoria célula a célula sobre o SHA
  `04c4667`, com os 7 workflows de CI verdes **no mesmo commit**
  (guardas, testes-a, testes-b, dtbs, apply-check, qemu-smoke e build).
  Número e prova apontam para o mesmo SHA: é isso que torna o placar
  auditável por terceiros. Daqui em diante a prova que move a % é a
  **prova executada na D8 no mesmo SHA** + re-auditoria; **CI hosted
  completo não trava** o avanço da % (confirmação assíncrona;
  divergência hosted no mesmo SHA rebaixa a célula). Hardware segue
  0/190. Regra completa: [CI e release](CI-E-RELEASE.md); checker
  `scripts/check-rodin-guardrail-d8.py`.
- O teto defensável é 87,37% @04c4667 (166/190 @04c4667); 88,95% @04c4667 (169/190 @04c4667) **não foi ratificado** (3 células doc do lote A falham a regra 2: markdown não credita célula). É o limite do que o trabalho
  offline pode creditar sem hardware. Acima dele, só prova no aparelho
  move o número — e hardware segue 0/190, contado à parte.
- Números antigos que ainda aparecem em documentos históricos estão
  rotulados como tais no [README](../README.md) (stale ou refutado em
  re-auditoria) e **não** devem ser citados como estado atual. Em caso
  de divergência entre documento antigo e esta consolidação, vale o
  número auditado acima, com SHA e CI nomeados.

## Método do placar: 190 células

O trabalho é decomposto em **190 células** (unidades verificáveis por
subsistema e tipo de artefato: DT, defconfig, driver, checker, teste,
patch, doc, build, QEMU, hardware etc.). Cada célula tem um estado:

| Estado | Significado |
|---|---|
| `provada` | artefato na `main` com prova executada e verde no HEAD auditado |
| `parcial` | existe artefato, mas a prova é incompleta ou a célula está suspensa (ver régua de toque) |
| `não` | sem artefato creditável ou sem prova |

Regras do método:

1. **Offline e hardware são placares separados.** Célula offline provada
   não credita nada em hardware; hardware só conta medido no aparelho,
   com OK nomeado. Por isso 85,26% @04c4667 offline convive com 0/190 de HW.
2. **Crédito exige artefato verificável na `main`**: objeto compilado,
   DTB via `dtc`, log QEMU reproduzível ou prova em hardware registrada.
   Lane, relatório, checker, manifesto e markdown **não** creditam
   célula nenhuma — papel não é prova.
3. **Célula creditada é reaudável.** Se a prova não reproduz no HEAD, a
   célula volta para parcial/não e o placar **desce**. Placar honesto
   vale mais que placar alto; foi assim que números anteriores foram
   refutados e corrigidos para baixo antes de subir de novo com prova.
4. **Régua única de toque** ([detalhe](regua-toque-unica.md)): uma célula
   só permanece `provada` após um delta se nem o artefato nem a cobertura
   dele (DTB/`.dtsi` incluídos, defconfig, workflow/CI, runner, baseline)
   foram tocados — ou se existe prova verde no HEAD auditado cobrindo a
   célula. Artefato ou cobertura tocados sem prova verde no HEAD =
   célula `suspensa`, contada como parcial. Prova ancestral verde não
   re-pina célula tocada. **Dúvida = suspensa**: campo desconhecido,
   cobertura incerta ou prova ambígua rebaixam, nunca promovem.
5. **Quem integra atualiza o placar no mesmo commit que traz a prova**,
   com o número conferido pelos checkers do repo. A prova é executada
   na D8 no mesmo SHA auditado; CI hosted completo não trava a %,
   mas hosted vermelho no mesmo SHA rebaixa a célula creditada.
   Staging, worktree e branch local não creditam: só a `main` única
   conta.

## Régua anti-inflação

> **Número só sobe com artefato na `main` + prova executada +
> re-auditoria.**

- Sem artefato na `main`, não há crédito — por melhor que a lane pareça.
- Sem prova executada (compilação, `dtc`, teste, QEMU, medição), não há
  crédito — checker de papel e documento não provam comportamento.
- Sem re-auditoria célula a célula sobre um SHA nomeado, o número novo
  não substitui o anterior — e o autor de uma célula não credita a
  própria célula.
- Flip de `status = "okay"` sem provider real compilando e linkado é
  regressão, não progresso: tudo nasce `disabled` e fail-closed.
- Promover gate ou placar em documento sem mudar a fonte reprova no
  checker de gates: a prova muda a fonte primeiro, e o checker é
  atualizado na mesma lane, com testes.

## Gates G0–G5 — estado honesto

Entrypoint canônico: `scripts/check-rodin-gates-g0-g5.py`
([detalhe](gates-g0-g5-checker-unico.md)). O checker valida a fonte real
e só tem um veredito possível hoje: `BLOQUEADO-NAO-FLASHABLE`.
`ENABLE_ALLOWED=0` e `HW=0` são constantes: não há flag, manifesto nem
variável de ambiente que levante. Exit 0 significa "invariantes valem
**e** gates seguem não cumpridos" — nunca autoriza enable/flash.

| Gate | Critério de saída | Estado |
|---|---|---|
| G0 inventário | HW/DTS/defconfig/patches inventariados, série de patches sem duplicado nem stale; documentos com NAO-FLASHABLE e `HW 0/190`, nenhum gate promovido no roadmap | **parcial** |
| G1 DT | `dtc` limpo, compatibles/bindings conferidos, exatamente 1 `status = "okay"` em todo o DTS (o `&uart0` do board), resto `disabled` provado | **em curso** |
| G2 clocks/power/IOMMU | providers reais compilando e linkados, consumidores resolvidos; todo `*_ENABLE_ALLOWED` como `0` literal, providers de clock/power `disabled` no board | **aberto** |
| G3 drivers/firmware | probe fail-closed evoluindo para funcional por subsistema, um flip por vez; labels críticos (storage/UFS, GPU, USB, áudio, consys/wifi/bt, touch, SPMI/PMIC, watchdog) `disabled`, sem `request_firmware` nos drivers | **aberto** |
| G4 userspace/térmica/OPP | rootfs, cooling real, cpufreq medido; OPP todo `disabled`, sem cpufreq habilitado no defconfig, `LOCALVERSION` com `nao-flashable` | **aberto** |
| G5 flash | OK explícito do Deivison nomeando a ação, HW provado subsistema a subsistema; nenhum comando/ferramenta de flash nos scripts | **BLOQUEADO** |

Gate só fecha com a prova do critério no HEAD da `main`; gate fechado
que regride reabre no mesmo commit que detectar a regressão. Nenhum
gate está fechado hoje — G0 parcial e G1 em curso são o estado real, e
G5 permanece bloqueado por construção até G0–G4 fecharem com prova.

## Por que compile-only não prova hardware

Compilar e linkar prova que o código é coerente com os contratos do
kernel — não que o aparelho funciona. Neste repo, a distância entre os
dois é explícita:

- **Tudo nasce `disabled`.** O DTS real do MT6899/rodin descreve clocks,
  pinctrl, IOMMU/SMI, USB, display, touch, GPU, modem, connsys, câmera,
  áudio, térmica, charger, NFC, fingerprint, PCIe, APU e SCP/sensorhub
  com valores vendor-verbatim, mas só o `uart0` está `okay`. Nó
  `disabled` não faz probe, não pede clock, não toca registrador.
- **Drivers são esqueleto fail-closed.** Eles validam o contrato e
  recusam probe até o provider existir. Um `.o` compilado de um driver
  que se recusa a ligar não prova o subsistema — prova a recusa.
- **QEMU não é o rodin.** O smoke test boota a `Image` na machine
  genérica `virt` até `Run /init`: prova que o kernel sobe em ambiente
  emulado, sem nenhum periférico real do MT6899 no caminho.
- **Provider ausente = comportamento desconhecido.** Sem clock/power/
  IOMMU reais provados, ligar um consumidor pode travar o barramento,
  esquentar sem cooling ou escrever onde não deve. É por isso que flip
  sem provider é regressão e que o placar de hardware é 0/190 mesmo com
  85,26% @04c4667 offline: são perguntas diferentes, com provas diferentes.

## Próximas fases

Na ordem de dependência do [roadmap](roadmap.md) — lacuna sem provider
da anterior pode avançar em modo fail-closed (`disabled` + checker),
mas não ganha crédito de funcional nem flip antes do provider:

1. **Fechar G0/G1**: inventário sem stale, série de patches sem
   duplicado, defconfig fonte única com round-trip, DT limpo com
   1 `okay` (uart0) provado no HEAD.
2. **G2 — providers**: clocks do MT6899 completos, pinctrl/EINT real,
   power (SCPSYS, SPMI/PMIC, charger, watchdog/RTC/suspend) e
   IOMMU/SMI/APU compilando, linkados e com consumidores resolvidos.
3. **G3 — drivers por subsistema, um flip por vez**: display/touch,
   GPU/USB/câmera, conectividade (connsys, modem CCCI, NFC,
   fingerprint), áudio/sensores/térmica — cada um só sai de
   fail-closed com provider + prova.
4. **G4 — userspace/térmica/OPP**: rootfs, cooling real e cpufreq
   medido, sem habilitar OPP antes da prova térmica.
5. **Placar rumo ao teto offline**: reauditar células a cada delta pela
   régua de toque, creditar só com prova nova na `main` e aproximar os
   85,26% @04c4667 do teto defensável de 87,37% @04c4667 (166/190 @04c4667; 169/190 não ratificado) sem inflar.
6. **G5 — hardware, só então**: com G0–G4 fechados e OK explícito do
   Deivison nomeando cada ação, provar HW subsistema a subsistema e
   mover o 0/190 com medição no aparelho. Até lá: **NAO-FLASHABLE**.

## Definição de 100%

190/190 células com prova e hardware provado (hoje HW=0) subsistema a subsistema,
gates G0–G4 fechados e G5 autorizado pelo Deivison. Até lá, o estado
honesto é o deste documento: **85,26% @04c4667 offline auditado
(162/190 @04c4667, CI 7/7 no mesmo SHA), teto defensável 87,37% @04c4667 (166/190 @04c4667; 169/190 não ratificado),
hardware 0/190, NAO-FLASHABLE.**
