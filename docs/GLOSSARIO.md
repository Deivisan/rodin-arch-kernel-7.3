# Glossário — rodin-arch-kernel-7.3

Termos usados no [README](../README.md), no [BUILD.md](BUILD.md), no
[roadmap](roadmap.md) e no [CONTRIBUTING.md](../CONTRIBUTING.md), em
pt-BR e no sentido que têm **neste repo**.

> **NAO-FLASHABLE, HW=0** vale para tudo abaixo: nenhum termo aqui
> autoriza gravar, reiniciar ou escrever no aparelho.

## Plataforma

- **rodin** — codename do POCO X7 Pro, o aparelho alvo deste port.
  Aparece no compatible `xiaomi,rodin`, no DTB `mt6899-rodin.dtb` e
  no defconfig `rodin_defconfig`.
- **MT6899** — SoC MediaTek do rodin (aarch64). É o chip para o qual
  DTS, clocks, pinctrl e drivers deste repo são escritos; compatible
  `mediatek,mt6899`.
- **Panthor** — driver DRM mainline para GPUs Mali de arquitetura
  CSF, como a Mali-G720 do MT6899. É o caminho da GPU aqui — nunca
  Panfrost (que é para Mali Midgard/Bifrost, outra geração).
- **MTU3** — controlador USB da MediaTek (MediaTek USB3), o IP de USB
  do MT6899. O port usa MTU3, não DWC3 (controlador de outro vendor,
  comum em outros SoCs).
- **SCP** — System Control Processor, coprocessador do MT6899 que
  roda firmware próprio e hospeda, entre outras coisas, o
  sensorhub. Sem firmware/provider provado, fica `disabled`.
- **LVTS** — Low Voltage Thermal Sensor, sensor térmico do MT6899.
  Exige calibração (efuse) e mapa térmico corretos antes de qualquer
  cooling/cpufreq confiar nele; há checkers fail-closed próprios.
- **PMIC** — Power Management IC, chip de gerenciamento de energia
  (rails/regulators, charger, gauge, RTC/watchdog). No rodin envolve
  a família MT6363/MT6368/MT6375 via SPMI/I2C; consumidor sem rail
  provado não liga.

## Árvore e build

- **DTS / DTB / dtc** — DTS (Device Tree Source, `.dts`/`.dtsi`) é o
  texto que descreve o hardware para o kernel; `dtc` (device tree
  compiler) compila o DTS em DTB (Device Tree Blob, binário) que o
  kernel lê no boot. Aqui o DTS real do MT6899/rodin nasce todo
  `disabled`, só `uart0` `okay`.
- **defconfig** — arquivo de configuração-semente do kernel
  (`arch/arm64/configs/rodin_defconfig`), **fonte única** das opções
  `CONFIG_*` deste port, com regen e checkers fail-closed no CI.
  Fragmento solto não é config.
- **overlay** — conjunto de arquivos rodin (DTS, defconfig, drivers,
  bindings, scripts) deste repo, aplicado sobre a árvore upstream
  pinada a cada build por `scripts/ci/inject_mt6899_overlay.py`. Não
  confundir com DT overlay (`.dtbo`), que não é o mecanismo aqui.
- **pin upstream** — commit exato da árvore Linux upstream sobre a
  qual o overlay é aplicado (v7.3.11, fetch raso automático na
  primeira compilação). Pin = versão travada e reproduzível, nunca
  "último mainline do dia". Ver [BUILD.md](BUILD.md).
- **apply-check** — job de CI que prova que a série de patches em
  `patches/rodin/` aplica limpo, em ordem, sobre a base pinada.
  Patch que não aplica reprova, mesmo que o overlay compile.
- **QEMU smoke** — teste rápido que boota a `Image` compilada no QEMU
  (machine `virt`) até `Run /init`, em ≤60s. Prova que o kernel
  sobe em ambiente emulado; **não** prova hardware do aparelho.
- **checkpatch** — `checkpatch.pl`, o verificador de estilo de patch
  do kernel. Roda sobre o `git diff`/`format-patch` antes de enviar
  (ver [CONTRIBUTING.md](../CONTRIBUTING.md)).

## Método

- **main única** — a `main` é a única branch remota e a única fonte
  de verdade. Trabalho nasce local (worktree/staging) e integra em
  lote nela; branch remota nova não existe neste repo.
- **lane** — frente de trabalho isolada, com escopo e arquivos
  próprios (sem colisão com outras lanes), que entrega patch real
  para integração na `main`. Lane é organização de trabalho, não
  progresso: lane pronta sem prova na `main` não credita nada.
- **staging** — área local onde lanes acumulam trabalho ainda não
  integrado/provado. Staging não credita placar, não é release e pode
  ser descartado na integração; só o que entra na `main` com prova
  conta.
- **checker** — script de verificação fail-closed (em `scripts/`,
  `check-*.py`/`check-*.sh`) que valida a fonte real (DTS, driver,
  config, workflow) e reprova com erro claro quando um invariante
  quebra. Checker de manifesto/papel, que só confere outro texto,
  não decide nada.
- **fail-closed** — princípio de nascer fechado: sem provider provado
  e prova executada, o nó fica `disabled`, o driver recusa probe e o
  CI reprova. O erro seguro é o padrão; ligar exige evidência.
- **provider** — subsistema que fornece o recurso que outro consome
  (clocks, regulators/power, IOMMU, pinctrl, IRQ…). Consumidor sem
  provider real compilando e linkado não vira `okay`.
- **gate G0–G5** — portões sequenciais antes de qualquer flash:
  G0 inventário, G1 DT (1 `okay`, resto `disabled`), G2
  clocks/power/IOMMU, G3 drivers/firmware, G4
  userspace/térmica/OPP, G5 flash. Gate só fecha com a prova do
  critério no HEAD da `main`; G5 exige ainda OK explícito do
  Deivison. Detalhe em
  [gates-g0-g5-checker-unico.md](gates-g0-g5-checker-unico.md) e
  [roadmap.md](roadmap.md).
- **placar / célula** — placar é a contagem de progresso em células
  de 190 (offline e hardware separados; HW segue 0/190). Célula é
  uma unidade auditável de subsistema/capacidade: só ganha crédito
  com artefato verificável na `main` (objeto compilado, DTB via dtc,
  log QEMU, prova em hardware) e perde o crédito se a prova não
  reproduzir no HEAD. Markdown, lane e checker não creditam célula.
- **NAO-FLASHABLE** — estado atual e trava do projeto: o kernel não
  deve ser gravado no aparelho. Zero flash, zero reboot de teste,
  zero escrita em UFS/GPT/partições e zero playback DL0/FS19xx até
  os gates G0–G5 fecharem e houver OK explícito do Deivison nomeando
  a ação. Compilar, passar no CI e bootar no QEMU não muda esse
  estado.
- **CI 7/7** — os 7 workflows de CI (guardas, testes-a, testes-b,
  dtbs, apply-check, qemu-smoke, build) verdes **no mesmo SHA**.
  Verde em commit vizinho não prova o commit atual.
