# Documentação — rodin-arch-kernel-7.3

Índice mestre da documentação do kernel Linux 7.3 para Arch Linux ARM
no POCO X7 Pro (codename `rodin`, SoC MediaTek `MT6899`, aarch64).

> [!CAUTION]
> **NAO-FLASHABLE — hardware 0/190.** Este kernel não deve ser gravado
> no aparelho. Zero flash, zero reboot de teste, zero escrita em
> UFS/GPT/partições e zero playback DL0/FS19xx até os gates fecharem
> **e** houver OK explícito do Deivison nomeando a ação. Tudo que toca
> hardware nasce `disabled` e fail-closed: sem provider provado, não
> liga. A página inicial do projeto é o [`README.md`](../README.md)
> da raiz.

## Começar aqui

| Quero… | Leia |
|---|---|
| Entender o estado atual e os avisos | [`README.md`](../README.md) (raiz) |
| Compilar offline, sem flash | [BUILD.md](BUILD.md) |
| Baixar os artefatos do checkpoint | [Release `checkpoint-2026-12-27`](https://github.com/Deivisan/rodin-arch-kernel-7.3/releases/tag/checkpoint-2026-12-27) — Image, DTB `mt6899-rodin`, System.map e SHA256SUMS; **não recomendado flashar** |
| Entender como o repo é organizado | [ARQUITETURA.md](ARQUITETURA.md) |
| Entender gates e placar | [GATES-E-PLACAR.md](GATES-E-PLACAR.md) |
| Entender CI e release | [CI-E-RELEASE.md](CI-E-RELEASE.md) |
| Contribuir | [CONTRIBUTING.md](../CONTRIBUTING.md) |
| Decifrar uma sigla | [GLOSSARIO.md](GLOSSARIO.md) |

O build é reproduzível a partir de um único clone: o script baixa a
árvore upstream pinada (Linux v7.3.11) na primeira compilação, aplica
o overlay rodin e gera `Image` + `mt6899-rodin.dtb` + `System.map`.
Não gera `boot.img` nem pacote de flash. Receita completa,
dependências (apt e pacman), toolchain clang/lld obrigatória e
caminho offline estão em [BUILD.md](BUILD.md).

## Arquitetura

- [ARQUITETURA.md](ARQUITETURA.md) — visão geral: overlay sobre a
  árvore upstream pinada, DTS, defconfig fonte única, drivers
  esqueleto fail-closed, bindings, checkers e série de patches.
- [metodologia-73.md](metodologia-73.md) — metodologia resumida:
  importação por subsistema em lotes, matriz gate×evidência, checker
  fail-closed, placar separado offline × hardware e gates G0–G5 antes
  de qualquer flash.
- [roadmap.md](roadmap.md) — lacunas por subsistema em ordem de
  dependência, definição de 100% e travas duras. **Atenção:** o
  cabeçalho numérico do roadmap está defasado em relação ao
  checkpoint; para o placar atual, vale o
  [`README.md`](../README.md) da raiz e
  [GATES-E-PLACAR.md](GATES-E-PLACAR.md).
- [rebase-total-73.md](rebase-total-73.md) — registro do rebase total
  para a base 7.3.

## Gates G0–G5

Gate só fecha com a prova do critério de saída no HEAD da `main`;
gate fechado que regride reabre no mesmo commit que detectar a
regressão. Critérios (detalhe e estado em
[GATES-E-PLACAR.md](GATES-E-PLACAR.md) e [roadmap.md](roadmap.md)):

| Gate | Critério de saída |
|---|---|
| G0 — inventário | HW/DTS/defconfig/patches inventariados, série sem duplicado nem stale |
| G1 — DT | `dtc` limpo, compatibles/bindings, só `uart0` `okay`, resto `disabled` provado |
| G2 — clocks/power/IOMMU | providers reais compilando e linkados, consumidores resolvidos |
| G3 — drivers/firmware | probe fail-closed → funcional por subsistema, um flip por vez |
| G4 — userspace/térmica/OPP | rootfs, cooling real, cpufreq medido |
| G5 — flash | OK explícito do Deivison, hardware provado subsistema a subsistema — **BLOQUEADO** |

- [gates-g0-g5-checker-unico.md](gates-g0-g5-checker-unico.md) —
  checker único dos gates.
- [GATES-E-PLACAR.md](GATES-E-PLACAR.md) — gates e placar consolidados.

## Placar e método

Números do checkpoint de 27/12/2026, re-auditados célula a célula
sobre o SHA com CI 7/7 verde no mesmo commit:

| Número | Rótulo |
|---|---|
| **162/190 @04c4667 = 85,26% @04c4667** @04c4667 | placar real offline auditado (162 provada / 24 parcial / 4 não) |
| 169/190 @04c4667 = 88,95% @04c4667 | teto rotulado offline sem hardware |
| **hardware 0/190** | **NAO-FLASHABLE** — nada provado no aparelho |

O placar offline e o de hardware são separados: compilar e linkar
não é funcionar no aparelho. Crédito exige artefato verificável na
`main` (objeto compilado, DTB via `dtc`, log QEMU reproduzível ou
prova em hardware registrada); lane, relatório, checker, manifesto e
markdown não creditam célula nenhuma. Célula já creditada é
reaudável: se a prova não reproduz no HEAD, o placar desce. Flip de
`status = "okay"` sem provider real compilando e linkado é regressão,
não progresso.

Números antigos que aparecem em documentos históricos (por exemplo
no cabeçalho do [roadmap.md](roadmap.md)) são registro da época, não
o placar atual — não usar como atual. Método completo em
[GATES-E-PLACAR.md](GATES-E-PLACAR.md),
[metodologia-73.md](metodologia-73.md) e na seção de metodologia do
[`README.md`](../README.md).

## DTS e defconfig

- DTS da placa:
  [`arch/arm64/boot/dts/mediatek/mt6899-rodin.dts`](../arch/arm64/boot/dts/mediatek/mt6899-rodin.dts),
  com fragmentos `mt6899*.dtsi` no mesmo diretório
  ([`arch/arm64/boot/dts/mediatek/`](../arch/arm64/boot/dts/mediatek/)).
  Valores vendor-verbatim, tudo `disabled`, só `uart0` `okay`.
- Defconfig fonte única:
  [`arch/arm64/configs/rodin_defconfig`](../arch/arm64/configs/rodin_defconfig),
  com regen e checkers fail-closed no CI.
- Bindings em
  [`Documentation/devicetree/bindings/`](../Documentation/devicetree/bindings/).
- Série de patches em [`patches/rodin/`](../patches/rodin/)
  (apply-check no CI; o mini-build usa overlay de arquivos, não
  aplica a série). Registros relacionados:
  [apply-0105-0122.md](apply-0105-0122.md),
  [build-image-0001-0112.md](build-image-0001-0112.md) e
  [regua-toque-unica.md](regua-toque-unica.md).
- Smoke test em QEMU: [qemu-smoke-rodin.md](qemu-smoke-rodin.md) —
  a Image boota na machine `virt` até `Run /init`.

## Subsistemas

Índice e regra de prova da pasta: [subsystems/README.md](subsystems/README.md).
São 22 documentos de subsistema, cada um referenciando compatible,
linha do `rodin_defconfig` e teste reais; a dimensão doc só conta
quando o checker valida as referências contra DTS/binding, defconfig
e testes da árvore, sem double-count entre subsistemas.

| Subsistema | Documento |
|---|---|
| Áudio | [subsystems/audio.md](subsystems/audio.md) |
| Boot / DT | [subsystems/boot-dt.md](subsystems/boot-dt.md) |
| Câmera | [subsystems/camera.md](subsystems/camera.md) |
| Charger / bateria | [subsystems/charger.md](subsystems/charger.md) |
| Clocks | [subsystems/clocks.md](subsystems/clocks.md) |
| Display | [subsystems/display.md](subsystems/display.md) |
| Fingerprint | [subsystems/fingerprint.md](subsystems/fingerprint.md) |
| Fingerprint (Xiaomi SPI/TEE) | [subsystems/fingerprint-xiaomi-spi-tee.md](subsystems/fingerprint-xiaomi-spi-tee.md) |
| GPS / connsys | [subsystems/gps-connsys.md](subsystems/gps-connsys.md) |
| GPU | [subsystems/gpu.md](subsystems/gpu.md) |
| IOMMU / SMI | [subsystems/iommu-smi.md](subsystems/iommu-smi.md) |
| Modem / CCCI | [subsystems/modem-ccci.md](subsystems/modem-ccci.md) |
| NFC | [subsystems/nfc.md](subsystems/nfc.md) |
| OPP / cpufreq | [subsystems/opp-cpufreq.md](subsystems/opp-cpufreq.md) |
| Pinctrl | [subsystems/pinctrl.md](subsystems/pinctrl.md) |
| Sensores | [subsystems/sensores.md](subsystems/sensores.md) |
| Suspend | [subsystems/suspend.md](subsystems/suspend.md) |
| Térmica / LVTS | [subsystems/termica-lvts.md](subsystems/termica-lvts.md) |
| Touch | [subsystems/touch.md](subsystems/touch.md) |
| UFS | [subsystems/ufs.md](subsystems/ufs.md) |
| USB | [subsystems/usb.md](subsystems/usb.md) |
| WiFi / BT | [subsystems/wifi-bt.md](subsystems/wifi-bt.md) |

## CI e workflows

CI honesto e fail-closed: sem script/prova é FAIL, nunca PASS
mascarado. São 7 workflows de CI mais o runner Modal pausado —
detalhe em [CI-E-RELEASE.md](CI-E-RELEASE.md):

| Workflow | Arquivo |
|---|---|
| Guardas | [`.github/workflows/ci-guardas.yml`](../.github/workflows/ci-guardas.yml) |
| Testes A | [`.github/workflows/ci-testes-a.yml`](../.github/workflows/ci-testes-a.yml) |
| Testes B | [`.github/workflows/ci-testes-b.yml`](../.github/workflows/ci-testes-b.yml) |
| DTBs | [`.github/workflows/ci-dtbs.yml`](../.github/workflows/ci-dtbs.yml) |
| Apply-check | [`.github/workflows/ci-apply-check.yml`](../.github/workflows/ci-apply-check.yml) |
| QEMU smoke | [`.github/workflows/qemu-smoke.yml`](../.github/workflows/qemu-smoke.yml) |
| Build | [`.github/workflows/ci-build.yml`](../.github/workflows/ci-build.yml) |
| Runner Modal (**pausado**, não disparar sem liberação) | [`.github/workflows/kernel-modal.yml`](../.github/workflows/kernel-modal.yml) |

No checkpoint `04c4667`, os 7 workflows de CI ficaram verdes no mesmo
SHA. A release do checkpoint está em
[checkpoint-2026-12-27](https://github.com/Deivisan/rodin-arch-kernel-7.3/releases/tag/checkpoint-2026-12-27)
(Image + DTB + System.map + SHA256SUMS, NAO-FLASHABLE).

## Contribuir

Guia completo em [CONTRIBUTING.md](../CONTRIBUTING.md); histórico e estado dos pull requests em [PRs.md](PRs.md). Resumo das
regras que valem para qualquer mudança:

1. Branch única: trabalho local em staging/worktree, integração em
   lote na `main`, sem branch remota nova.
2. Fail-closed sempre: nó novo nasce `disabled`, teste negativo
   obrigatório, sem provider provado não liga.
3. Placar só sobe com prova executada + re-auditoria; documento e
   checker de papel não creditam.
4. Hardware só conta medido no aparelho, com OK explícito do
   Deivison nomeando a ação — nenhuma contribuição autoriza flash,
   reboot de teste ou escrita em partições.
5. Segredo, IP privado e caminho-home nunca entram no diff.

## Glossário

Siglas e termos do projeto (rodin, MT6899, DTS/DTB, defconfig,
fail-closed, gate, célula, placar, provider, checker, overlay,
NAO-FLASHABLE) estão em [GLOSSARIO.md](GLOSSARIO.md).

## Histórico e registros

Documentos de época das frentes de trabalho. Servem como registro e
evidência do caminho percorrido; números neles são os da data de cada
arquivo e **não** substituem o placar atual acima.

- [swarm/](swarm/) — registros das lanes de trabalho por subsistema e
  por onda (auditorias, checkers, placares parciais da época).
- [real/](real/) — registros de trabalho sobre artefatos reais:
  defconfig (fragmentos, full, auditoria de símbolos descartados),
  clocks/pinctrl, display/touch, QEMU local e evidência vendor de
  LVTS. Inclui também um patch proposto de DSI, ainda não aplicado.
- [power/](power/) — mapas de consumidores de rails dos PMICs
  MT6363/MT6368:
  [power/mt6363-main-pmic.md](power/mt6363-main-pmic.md),
  [power/mt6363-rail-consumers.md](power/mt6363-rail-consumers.md) e
  [power/mt6368-rail-consumers.md](power/mt6368-rail-consumers.md).
- [assets/](assets/) — imagens usadas no
  [`README.md`](../README.md) da raiz.

---

Feito no ecossistema **DeiviTech** · Arch Linux ARM · prova antes de
porcentagem.
