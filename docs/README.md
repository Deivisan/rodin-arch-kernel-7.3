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
| Acompanhar o port em linguagem simples, com imagens | [Status público do Arch Linux no Rodin](STATUS-PORT.md) |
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
| 166/190 @04c4667 = 87,37% @04c4667 | teto defensável offline sem hardware (169/190 @04c4667 = 88,95% @04c4667 não ratificado: 3 células doc do lote A falham a regra 2) |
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
mascarado. São 7 workflows de CI mais o runner Modal manual (`workflow_dispatch`, fora do gate) —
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
| Runner Modal (**manual** via `workflow_dispatch`, fora do gate; não disparar sem liberação) | [`.github/workflows/kernel-modal.yml`](../.github/workflows/kernel-modal.yml) |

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

### `power/` — rails dos PMICs

Mapas de consumidores de rails dos PMICs MT6363/MT6368:

- [power/mt6363-main-pmic.md](power/mt6363-main-pmic.md)
- [power/mt6363-rail-consumers.md](power/mt6363-rail-consumers.md)
- [power/mt6368-rail-consumers.md](power/mt6368-rail-consumers.md)

### `real/` — artefatos reais

Registros sobre artefatos reais: defconfig (fragmentos, full, auditoria de símbolos descartados), clocks/pinctrl, display/touch, QEMU local e evidência vendor de LVTS; inclui patch proposto de DSI, ainda não aplicado.

- [real/0001-dsi0-retarget-hs-dphy-mipi_tx_config0-PROPOSTO.patch](real/0001-dsi0-retarget-hs-dphy-mipi_tx_config0-PROPOSTO.patch)
- [real/73-ci-defconfig.md](real/73-ci-defconfig.md)
- [real/73-clk-pinctrl-image.md](real/73-clk-pinctrl-image.md)
- [real/73-defconfig-dropped-audit.md](real/73-defconfig-dropped-audit.md)
- [real/73-defconfig-fragmentos.md](real/73-defconfig-fragmentos.md)
- [real/73-defconfig-full.md](real/73-defconfig-full.md)
- [real/73-orch3-01-dsi-gap.md](real/73-orch3-01-dsi-gap.md)
- [real/73-orch3-04-focaltech-dual-source.md](real/73-orch3-04-focaltech-dual-source.md)
- [real/73-orch3-07-defconfig.md](real/73-orch3-07-defconfig.md)
- [real/73-orch3-display-touch.md](real/73-orch3-display-touch.md)
- [real/73-qemu-smoke-local.md](real/73-qemu-smoke-local.md)
- [real/lvts39-evidencia-vendor.md](real/lvts39-evidencia-vendor.md)

### `swarm/` — registros das lanes (300 arquivos)

Registros das lanes de trabalho por subsistema e por onda (auditorias, checkers, placares parciais da época). Números neles são históricos; placares antigos, 54/190 stale, levam banner SUPERSEDED apontando para [GATES-E-PLACAR.md](GATES-E-PLACAR.md). Fixtures e modelos em `lab/` e `tests/` que citam esse valor são baseline histórica da época da lane (dado de teste, não placar vigente); o vigente é 85,26% @04c4667.

- **w1** (50): [w1-73-archpkg.md](swarm/w1-73-archpkg.md) · [w1-73-audio.md](swarm/w1-73-audio.md) · [w1-73-battery.md](swarm/w1-73-battery.md) · [w1-73-boot.md](swarm/w1-73-boot.md) · [w1-73-bt.md](swarm/w1-73-bt.md) · [w1-73-cam.md](swarm/w1-73-cam.md) · [w1-73-charger.md](swarm/w1-73-charger.md) · [w1-73-checkpatch.md](swarm/w1-73-checkpatch.md) · [w1-73-ci.md](swarm/w1-73-ci.md) · [w1-73-clk.md](swarm/w1-73-clk.md) · [w1-73-connsys.md](swarm/w1-73-connsys.md) · [w1-73-defconfig.md](swarm/w1-73-defconfig.md) · [w1-73-disp.md](swarm/w1-73-disp.md) · [w1-73-dt.md](swarm/w1-73-dt.md) · [w1-73-fprint.md](swarm/w1-73-fprint.md) · [w1-73-gates.md](swarm/w1-73-gates.md) · [w1-73-gpio.md](swarm/w1-73-gpio.md) · [w1-73-gps.md](swarm/w1-73-gps.md) · [w1-73-gpu.md](swarm/w1-73-gpu.md) · [w1-73-i2c.md](swarm/w1-73-i2c.md) · [w1-73-import.md](swarm/w1-73-import.md) · [w1-73-initramfs.md](swarm/w1-73-initramfs.md) · [w1-73-iommu.md](swarm/w1-73-iommu.md) · [w1-73-keys.md](swarm/w1-73-keys.md) · [w1-73-led.md](swarm/w1-73-led.md) · [w1-73-mailbox.md](swarm/w1-73-mailbox.md) · [w1-73-mmc.md](swarm/w1-73-mmc.md) · [w1-73-modem.md](swarm/w1-73-modem.md) · [w1-73-net.md](swarm/w1-73-net.md) · [w1-73-nfc.md](swarm/w1-73-nfc.md) · [w1-73-opp.md](swarm/w1-73-opp.md) · [w1-73-overlay.md](swarm/w1-73-overlay.md) · [w1-73-pac.md](swarm/w1-73-pac.md) · [w1-73-pinctrl.md](swarm/w1-73-pinctrl.md) · [w1-73-placar.md](swarm/w1-73-placar.md) · [w1-73-pmic.md](swarm/w1-73-pmic.md) · [w1-73-qemu.md](swarm/w1-73-qemu.md) · [w1-73-regulator.md](swarm/w1-73-regulator.md) · [w1-73-rtc.md](swarm/w1-73-rtc.md) · [w1-73-scp.md](swarm/w1-73-scp.md) · [w1-73-sens.md](swarm/w1-73-sens.md) · [w1-73-spi.md](swarm/w1-73-spi.md) · [w1-73-suspend.md](swarm/w1-73-suspend.md) · [w1-73-tear.md](swarm/w1-73-tear.md) · [w1-73-therm.md](swarm/w1-73-therm.md) · [w1-73-touch.md](swarm/w1-73-touch.md) · [w1-73-ufs.md](swarm/w1-73-ufs.md) · [w1-73-usb.md](swarm/w1-73-usb.md) · [w1-73-vpu.md](swarm/w1-73-vpu.md) · [w1-73-wifi.md](swarm/w1-73-wifi.md)
- **w2** (10): [w2-73-audio2.md](swarm/w2-73-audio2.md) · [w2-73-boot2.md](swarm/w2-73-boot2.md) · [w2-73-cam2.md](swarm/w2-73-cam2.md) · [w2-73-clk2.md](swarm/w2-73-clk2.md) · [w2-73-disp2.md](swarm/w2-73-disp2.md) · [w2-73-dt2.md](swarm/w2-73-dt2.md) · [w2-73-gpu2.md](swarm/w2-73-gpu2.md) · [w2-73-modem2.md](swarm/w2-73-modem2.md) · [w2-73-touch2.md](swarm/w2-73-touch2.md) · [w2-73-wifi2.md](swarm/w2-73-wifi2.md)
- **w3** (25): [w3-73-audio3.md](swarm/w3-73-audio3.md) · [w3-73-boot3.md](swarm/w3-73-boot3.md) · [w3-73-cam3.md](swarm/w3-73-cam3.md) · [w3-73-charger3.md](swarm/w3-73-charger3.md) · [w3-73-ci3.md](swarm/w3-73-ci3.md) · [w3-73-clk3.md](swarm/w3-73-clk3.md) · [w3-73-disp3.md](swarm/w3-73-disp3.md) · [w3-73-dt3.md](swarm/w3-73-dt3.md) · [w3-73-fprint3.md](swarm/w3-73-fprint3.md) · [w3-73-gps3.md](swarm/w3-73-gps3.md) · [w3-73-gpu3.md](swarm/w3-73-gpu3.md) · [w3-73-modem3.md](swarm/w3-73-modem3.md) · [w3-73-net3.md](swarm/w3-73-net3.md) · [w3-73-nfc3.md](swarm/w3-73-nfc3.md) · [w3-73-opp3.md](swarm/w3-73-opp3.md) · [w3-73-pac3.md](swarm/w3-73-pac3.md) · [w3-73-placar3.md](swarm/w3-73-placar3.md) · [w3-73-qemu3.md](swarm/w3-73-qemu3.md) · [w3-73-sens3.md](swarm/w3-73-sens3.md) · [w3-73-suspend3.md](swarm/w3-73-suspend3.md) · [w3-73-therm3.md](swarm/w3-73-therm3.md) · [w3-73-touch3.md](swarm/w3-73-touch3.md) · [w3-73-ufs3.md](swarm/w3-73-ufs3.md) · [w3-73-usb3.md](swarm/w3-73-usb3.md) · [w3-73-wifi3.md](swarm/w3-73-wifi3.md)
- **w4** (13): [w4-73-audio4.md](swarm/w4-73-audio4.md) · [w4-73-boot4.md](swarm/w4-73-boot4.md) · [w4-73-cam4.md](swarm/w4-73-cam4.md) · [w4-73-ci4.md](swarm/w4-73-ci4.md) · [w4-73-disp4.md](swarm/w4-73-disp4.md) · [w4-73-dt4.md](swarm/w4-73-dt4.md) · [w4-73-gpu4.md](swarm/w4-73-gpu4.md) · [w4-73-modem4.md](swarm/w4-73-modem4.md) · [w4-73-therm4.md](swarm/w4-73-therm4.md) · [w4-73-touch4.md](swarm/w4-73-touch4.md) · [w4-73-ufs4.md](swarm/w4-73-ufs4.md) · [w4-73-usb4.md](swarm/w4-73-usb4.md) · [w4-73-wifi4.md](swarm/w4-73-wifi4.md)
- **w5** (15): [w5-73-audio5.md](swarm/w5-73-audio5.md) · [w5-73-boot5.md](swarm/w5-73-boot5.md) · [w5-73-cam5.md](swarm/w5-73-cam5.md) · [w5-73-ci5.md](swarm/w5-73-ci5.md) · [w5-73-clk5.md](swarm/w5-73-clk5.md) · [w5-73-disp5.md](swarm/w5-73-disp5.md) · [w5-73-dt5.md](swarm/w5-73-dt5.md) · [w5-73-gpu5.md](swarm/w5-73-gpu5.md) · [w5-73-modem5.md](swarm/w5-73-modem5.md) · [w5-73-placar5.md](swarm/w5-73-placar5.md) · [w5-73-therm5.md](swarm/w5-73-therm5.md) · [w5-73-touch5.md](swarm/w5-73-touch5.md) · [w5-73-ufs5.md](swarm/w5-73-ufs5.md) · [w5-73-usb5.md](swarm/w5-73-usb5.md) · [w5-73-wifi5.md](swarm/w5-73-wifi5.md)
- **w6** (15): [w6-73-audio6.md](swarm/w6-73-audio6.md) · [w6-73-boot6.md](swarm/w6-73-boot6.md) · [w6-73-cam6.md](swarm/w6-73-cam6.md) · [w6-73-clk6.md](swarm/w6-73-clk6.md) · [w6-73-disp6.md](swarm/w6-73-disp6.md) · [w6-73-dt6.md](swarm/w6-73-dt6.md) · [w6-73-gpu6.md](swarm/w6-73-gpu6.md) · [w6-73-modem6.md](swarm/w6-73-modem6.md) · [w6-73-opp6.md](swarm/w6-73-opp6.md) · [w6-73-sens6.md](swarm/w6-73-sens6.md) · [w6-73-therm6.md](swarm/w6-73-therm6.md) · [w6-73-touch6.md](swarm/w6-73-touch6.md) · [w6-73-ufs6.md](swarm/w6-73-ufs6.md) · [w6-73-usb6.md](swarm/w6-73-usb6.md) · [w6-73-wifi6.md](swarm/w6-73-wifi6.md)
- **w7** (15): [w7-73-bt7.md](swarm/w7-73-bt7.md) · [w7-73-charger7.md](swarm/w7-73-charger7.md) · [w7-73-fprint7.md](swarm/w7-73-fprint7.md) · [w7-73-gpio7.md](swarm/w7-73-gpio7.md) · [w7-73-gps7.md](swarm/w7-73-gps7.md) · [w7-73-i2c7.md](swarm/w7-73-i2c7.md) · [w7-73-initramfs7.md](swarm/w7-73-initramfs7.md) · [w7-73-mailbox7.md](swarm/w7-73-mailbox7.md) · [w7-73-nfc7.md](swarm/w7-73-nfc7.md) · [w7-73-pmic7.md](swarm/w7-73-pmic7.md) · [w7-73-regulator7.md](swarm/w7-73-regulator7.md) · [w7-73-rtc7.md](swarm/w7-73-rtc7.md) · [w7-73-scp7.md](swarm/w7-73-scp7.md) · [w7-73-spi7.md](swarm/w7-73-spi7.md) · [w7-73-suspend7.md](swarm/w7-73-suspend7.md)
- **w8** (15): [w8-73-archpkg8.md](swarm/w8-73-archpkg8.md) · [w8-73-checkpatch8.md](swarm/w8-73-checkpatch8.md) · [w8-73-ci8.md](swarm/w8-73-ci8.md) · [w8-73-connsys8.md](swarm/w8-73-connsys8.md) · [w8-73-defconfig8.md](swarm/w8-73-defconfig8.md) · [w8-73-gates8.md](swarm/w8-73-gates8.md) · [w8-73-import8.md](swarm/w8-73-import8.md) · [w8-73-iommu8.md](swarm/w8-73-iommu8.md) · [w8-73-led8.md](swarm/w8-73-led8.md) · [w8-73-mmc8.md](swarm/w8-73-mmc8.md) · [w8-73-net8.md](swarm/w8-73-net8.md) · [w8-73-overlay8.md](swarm/w8-73-overlay8.md) · [w8-73-placar8.md](swarm/w8-73-placar8.md) · [w8-73-qemu8.md](swarm/w8-73-qemu8.md) · [w8-73-vpu8.md](swarm/w8-73-vpu8.md)
- **w9** (20): [w9-73-alsaucm9.md](swarm/w9-73-alsaucm9.md) · [w9-73-binder9.md](swarm/w9-73-binder9.md) · [w9-73-cgroup9.md](swarm/w9-73-cgroup9.md) · [w9-73-cpuidle9.md](swarm/w9-73-cpuidle9.md) · [w9-73-dmaheap9.md](swarm/w9-73-dmaheap9.md) · [w9-73-efi9.md](swarm/w9-73-efi9.md) · [w9-73-erofs9.md](swarm/w9-73-erofs9.md) · [w9-73-fuelgauge9.md](swarm/w9-73-fuelgauge9.md) · [w9-73-haptics9.md](swarm/w9-73-haptics9.md) · [w9-73-kexec9.md](swarm/w9-73-kexec9.md) · [w9-73-lsm9.md](swarm/w9-73-lsm9.md) · [w9-73-mediac9.md](swarm/w9-73-mediac9.md) · [w9-73-pmu9.md](swarm/w9-73-pmu9.md) · [w9-73-pwm9.md](swarm/w9-73-pwm9.md) · [w9-73-rng9.md](swarm/w9-73-rng9.md) · [w9-73-sched9.md](swarm/w9-73-sched9.md) · [w9-73-tpm9.md](swarm/w9-73-tpm9.md) · [w9-73-typecpd9.md](swarm/w9-73-typecpd9.md) · [w9-73-watchdog9.md](swarm/w9-73-watchdog9.md) · [w9-73-zram9.md](swarm/w9-73-zram9.md)
- **w10** (11): [w10-73-counter10.md](swarm/w10-73-counter10.md) · [w10-73-devfreq10.md](swarm/w10-73-devfreq10.md) · [w10-73-dmaengine10.md](swarm/w10-73-dmaengine10.md) · [w10-73-hwmon10.md](swarm/w10-73-hwmon10.md) · [w10-73-icc10.md](swarm/w10-73-icc10.md) · [w10-73-iio10.md](swarm/w10-73-iio10.md) · [w10-73-nvmem10.md](swarm/w10-73-nvmem10.md) · [w10-73-phy10.md](swarm/w10-73-phy10.md) · [w10-73-pinctrl10.md](swarm/w10-73-pinctrl10.md) · [w10-73-reset10.md](swarm/w10-73-reset10.md) · [w10-73-soundwire10.md](swarm/w10-73-soundwire10.md)
- **w11** (12): [w11-73-clk11.md](swarm/w11-73-clk11.md) · [w11-73-devlink11.md](swarm/w11-73-devlink11.md) · [w11-73-extcon11.md](swarm/w11-73-extcon11.md) · [w11-73-firmware11.md](swarm/w11-73-firmware11.md) · [w11-73-input11.md](swarm/w11-73-input11.md) · [w11-73-ledtrig11.md](swarm/w11-73-ledtrig11.md) · [w11-73-mfd11.md](swarm/w11-73-mfd11.md) · [w11-73-mtd11.md](swarm/w11-73-mtd11.md) · [w11-73-opp11.md](swarm/w11-73-opp11.md) · [w11-73-pstore11.md](swarm/w11-73-pstore11.md) · [w11-73-regmap11.md](swarm/w11-73-regmap11.md) · [w11-73-socinfo11.md](swarm/w11-73-socinfo11.md)
- **w12** (21): [w12-73-audio12.md](swarm/w12-73-audio12.md) · [w12-73-boot12.md](swarm/w12-73-boot12.md) · [w12-73-bt12.md](swarm/w12-73-bt12.md) · [w12-73-cam12.md](swarm/w12-73-cam12.md) · [w12-73-charger12.md](swarm/w12-73-charger12.md) · [w12-73-drm12.md](swarm/w12-73-drm12.md) · [w12-73-dt12.md](swarm/w12-73-dt12.md) · [w12-73-fprint12.md](swarm/w12-73-fprint12.md) · [w12-73-gps12.md](swarm/w12-73-gps12.md) · [w12-73-gpu12.md](swarm/w12-73-gpu12.md) · [w12-73-irq12.md](swarm/w12-73-irq12.md) · [w12-73-modem12.md](swarm/w12-73-modem12.md) · [w12-73-nfc12.md](swarm/w12-73-nfc12.md) · [w12-73-placar12.md](swarm/w12-73-placar12.md) · [w12-73-suspend12.md](swarm/w12-73-suspend12.md) · [w12-73-therm12.md](swarm/w12-73-therm12.md) · [w12-73-timer12.md](swarm/w12-73-timer12.md) · [w12-73-touch12.md](swarm/w12-73-touch12.md) · [w12-73-ufs12.md](swarm/w12-73-ufs12.md) · [w12-73-usb12.md](swarm/w12-73-usb12.md) · [w12-73-wifi12.md](swarm/w12-73-wifi12.md)
- **w13** (10): [w13-73-archpkg13.md](swarm/w13-73-archpkg13.md) · [w13-73-checkpatch13.md](swarm/w13-73-checkpatch13.md) · [w13-73-ci13.md](swarm/w13-73-ci13.md) · [w13-73-defconfig13.md](swarm/w13-73-defconfig13.md) · [w13-73-gates13.md](swarm/w13-73-gates13.md) · [w13-73-import13.md](swarm/w13-73-import13.md) · [w13-73-iommu13.md](swarm/w13-73-iommu13.md) · [w13-73-kvm13.md](swarm/w13-73-kvm13.md) · [w13-73-overlay13.md](swarm/w13-73-overlay13.md) · [w13-73-qemu13.md](swarm/w13-73-qemu13.md)
- **w14** (15): [w14-73-bpf14.md](swarm/w14-73-bpf14.md) · [w14-73-crypto14.md](swarm/w14-73-crypto14.md) · [w14-73-dmverity14.md](swarm/w14-73-dmverity14.md) · [w14-73-f2fs14.md](swarm/w14-73-f2fs14.md) · [w14-73-iouring14.md](swarm/w14-73-iouring14.md) · [w14-73-kasan14.md](swarm/w14-73-kasan14.md) · [w14-73-landlock14.md](swarm/w14-73-landlock14.md) · [w14-73-livepatch14.md](swarm/w14-73-livepatch14.md) · [w14-73-mm14.md](swarm/w14-73-mm14.md) · [w14-73-modules14.md](swarm/w14-73-modules14.md) · [w14-73-netfilter14.md](swarm/w14-73-netfilter14.md) · [w14-73-overlayfs14.md](swarm/w14-73-overlayfs14.md) · [w14-73-seccomp14.md](swarm/w14-73-seccomp14.md) · [w14-73-systemd14.md](swarm/w14-73-systemd14.md) · [w14-73-wireguard14.md](swarm/w14-73-wireguard14.md)
- **w15** (20): [w15-73-audit15.md](swarm/w15-73-audit15.md) · [w15-73-cma15.md](swarm/w15-73-cma15.md) · [w15-73-compaction15.md](swarm/w15-73-compaction15.md) · [w15-73-damon15.md](swarm/w15-73-damon15.md) · [w15-73-fanotify15.md](swarm/w15-73-fanotify15.md) · [w15-73-hugetlb15.md](swarm/w15-73-hugetlb15.md) · [w15-73-ima15.md](swarm/w15-73-ima15.md) · [w15-73-keyring15.md](swarm/w15-73-keyring15.md) · [w15-73-ksm15.md](swarm/w15-73-ksm15.md) · [w15-73-memfd15.md](swarm/w15-73-memfd15.md) · [w15-73-mglru15.md](swarm/w15-73-mglru15.md) · [w15-73-namespaces15.md](swarm/w15-73-namespaces15.md) · [w15-73-numabalancing15.md](swarm/w15-73-numabalancing15.md) · [w15-73-oom15.md](swarm/w15-73-oom15.md) · [w15-73-pagemigration15.md](swarm/w15-73-pagemigration15.md) · [w15-73-psi15.md](swarm/w15-73-psi15.md) · [w15-73-ptrace15.md](swarm/w15-73-ptrace15.md) · [w15-73-swap15.md](swarm/w15-73-swap15.md) · [w15-73-thp15.md](swarm/w15-73-thp15.md) · [w15-73-uffd15.md](swarm/w15-73-uffd15.md)
- **w16** (21): [w16-73-block16.md](swarm/w16-73-block16.md) · [w16-73-dentry16.md](swarm/w16-73-dentry16.md) · [w16-73-epoll16.md](swarm/w16-73-epoll16.md) · [w16-73-futex16.md](swarm/w16-73-futex16.md) · [w16-73-io16.md](swarm/w16-73-io16.md) · [w16-73-net16.md](swarm/w16-73-net16.md) · [w16-73-pagealloc16.md](swarm/w16-73-pagealloc16.md) · [w16-73-pagecache16.md](swarm/w16-73-pagecache16.md) · [w16-73-percpu16.md](swarm/w16-73-percpu16.md) · [w16-73-pipe16.md](swarm/w16-73-pipe16.md) · [w16-73-rcu16.md](swarm/w16-73-rcu16.md) · [w16-73-readahead16.md](swarm/w16-73-readahead16.md) · [w16-73-sched16.md](swarm/w16-73-sched16.md) · [w16-73-signal16.md](swarm/w16-73-signal16.md) · [w16-73-slab16.md](swarm/w16-73-slab16.md) · [w16-73-socket16.md](swarm/w16-73-socket16.md) · [w16-73-softirq16.md](swarm/w16-73-softirq16.md) · [w16-73-timer16.md](swarm/w16-73-timer16.md) · [w16-73-vfs16.md](swarm/w16-73-vfs16.md) · [w16-73-vmalloc16.md](swarm/w16-73-vmalloc16.md) · [w16-73-workqueue16.md](swarm/w16-73-workqueue16.md)
- **w17** (8): [w17-73-aio17.md](swarm/w17-73-aio17.md) · [w17-73-directio17.md](swarm/w17-73-directio17.md) · [w17-73-journal17.md](swarm/w17-73-journal17.md) · [w17-73-lease17.md](swarm/w17-73-lease17.md) · [w17-73-lock17.md](swarm/w17-73-lock17.md) · [w17-73-quota17.md](swarm/w17-73-quota17.md) · [w17-73-sync17.md](swarm/w17-73-sync17.md) · [w17-73-writeback17.md](swarm/w17-73-writeback17.md)
- **outras** (4): [backlog2309-02-modem.md](swarm/backlog2309-02-modem.md) · [ok09-73-placar.md](swarm/ok09-73-placar.md) · [onda5-connsys.md](swarm/onda5-connsys.md) · [prox0015-lane02-gpu.md](swarm/prox0015-lane02-gpu.md)

- [assets/](assets/) — imagens usadas no
  [`README.md`](../README.md) da raiz.

---

Feito no ecossistema **DeiviTech** · Arch Linux ARM · prova antes de
porcentagem.
