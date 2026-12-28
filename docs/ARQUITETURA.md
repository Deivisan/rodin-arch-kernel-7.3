# Arquitetura — rodin-arch-kernel-7.3

> [!CAUTION]
> **NAO-FLASHABLE.** Este kernel **não** deve ser gravado no aparelho.
> Zero flash, zero reboot de teste, zero escrita em UFS/GPT/partições e
> zero playback DL0/FS19xx até os gates fecharem **e** houver OK
> explícito do Deivison nomeando a ação. Hardware segue **0/190
> (HW=0)**: compilar, linkar e bootar em QEMU não é funcionar no
> aparelho. Tudo que toca hardware nasce `disabled` e fail-closed —
> sem provider provado, não liga.

Este documento descreve a arquitetura do port Linux 7.3 para o POCO
X7 Pro: o que é overlay, o que é upstream, como o device tree está
organizado, por que o defconfig e o compilador são do jeito que são e
onde mora cada driver. O estado e o placar vivem no
[README](../README.md); a receita de compilação vive em
[BUILD.md](BUILD.md); o detalhe de cada subsistema vive em
[subsystems/](subsystems/README.md).

## 1. Alvo

| Item | Valor |
|---|---|
| Aparelho | POCO X7 Pro |
| Codename | `rodin` |
| SoC | MediaTek MT6899 |
| Arquitetura | `aarch64` (`arch/arm64`) |
| Distro alvo | Arch Linux ARM |
| Kernel | Linux 7.3.11, estilo mainline |
| Compatible da placa | `xiaomi,rodin` |
| Estado | **NAO-FLASHABLE**, HW=0 |

É um port mainline-style: DTS e drivers escritos contra as APIs do
kernel upstream, com valores de hardware (endereços, clocks, pinmux,
interrupções) transcritos verbatim da referência do fabricante, sem
importar a pilha vendor inteira. Onde o contrato de um provider ainda
não está provado, o nó fica `disabled` e o driver correspondente é um
esqueleto fail-closed: valida o contrato e recusa o probe em vez de
tentar operar hardware que não entende.

## 2. Overlay sobre upstream pinado

Este repositório **não** contém a árvore completa do kernel. Ele
contém o **overlay rodin** — DTS, defconfig, drivers MT6899,
bindings, checkers, scripts, testes, documentação e a série de
patches — que é aplicado sobre uma árvore upstream pinada por commit
exato:

| Item | Valor |
|---|---|
| Versão upstream | Linux v7.3.11 |
| Commit pinado | `5e357b17c0c27529e0b1b9f1cf9abac3050b4d6f` |
| Origem padrão | `https://github.com/gregkh/linux.git` (sobrescrevível com `KERNEL_URL`) |
| Destino local | `.kernel-tree/` (sobrescrevível com `KERNEL_TREE`) |
| Saída | `.kernel-out/` (sobrescrevível com `KERNEL_OUT`) |
| Script | `scripts/ci/mini-build.sh` |
| Injeção do overlay | `scripts/ci/inject_mt6899_overlay.py` |

Consequências dessa escolha:

- **Clonar só este repo compila do começo ao fim.** Na primeira
  compilação o script faz fetch raso do commit pinado (precisa de
  internet) e reaplica o overlay do zero; nas seguintes, reaproveita
  `.kernel-tree/` sem baixar de novo. O caminho totalmente offline
  (espelho local) está em [BUILD.md](BUILD.md).
- **Não é tarball nem submodule:** é fetch git pinado por commit. A
  base nunca anda sozinha — trocar a versão upstream é uma decisão
  explícita, com novo pin e revalidação.
- **A série de patches é artefato de revisão, não o mecanismo de
  build.** `patches/rodin/` carrega a série numerada e o CI roda
  apply-check sobre ela; o mini-build em si usa overlay de arquivos,
  não aplica a série.
- **Nenhum firmware/blob vendor é necessário** para compilar: tudo
  que tocaria hardware nasce `disabled` (ver §3).
- A saída é `Image` + `mt6899-rodin.dtb` + `System.map`. Não se gera
  `boot.img` nem pacote de flash — coerente com o estado
  NAO-FLASHABLE.

O layout do overlay espelha o layout upstream, para a injeção ser
mecânica e auditável:

```text
arch/arm64/boot/dts/mediatek/   DTS do MT6899/rodin (ver §3)
arch/arm64/configs/             rodin_defconfig + fragmentos .config
drivers/                        drivers MT6899 por área (ver §5)
sound/soc/                      áudio
include/dt-bindings/, include/rodin/
Documentation/devicetree/bindings/
patches/rodin/                  série de patches (apply-check no CI)
scripts/, tests/, docs/         build, checkers, testes, documentação
.github/workflows/              CI fail-closed
```

## 3. Device tree: fail-closed, só `uart0` okay

O DTS vive em `arch/arm64/boot/dts/mediatek/` e é dividido em duas
camadas:

- **`mt6899.dtsi`** — a descrição do SoC, que inclui os fragmentos
  por subsistema (`mt6899-clocks.dtsi`, `mt6899-pinmux.dtsi`,
  `mt6899-iommu-smi.dtsi`, `mt6899-usb.dtsi`, `mt6899-gpu.dtsi`,
  `mt6899-modem.dtsi`, `mt6899-connsys.dtsi`, `mt6899-camera.dtsi`,
  `mt6899-scp-sensorhub.dtsi`, `mt6899-mt6363.dtsi`,
  `mt6899-storage.dtsi`, entre outros). Cada fragmento descreve os
  nós do seu bloco com valores vendor-verbatim.
- **`mt6899-rodin.dts`** — a placa: inclui o `.dtsi` do SoC, declara
  `compatible = "xiaomi,rodin"` e ajusta o que é específico do
  aparelho (painel, touch, charger, sensores, fingerprint etc.),
  também via fragmentos `mt6899-rodin-*.dtsi` e os fragmentos de
  placa correspondentes.

A regra que governa as duas camadas é **fail-closed**:

- **Só `uart0` está `okay`.** É o console mínimo e o único nó de
  hardware habilitado.
- **Todo o resto nasce `disabled`**: clocks consumidores, pinctrl,
  IOMMU/SMI, USB, display, touch, GPU, modem CCCI, connsys, câmera,
  áudio, thermal LVTS, charger, NFC, fingerprint, PCIe, APU e
  SCP/sensorhub.
- Nó novo nasce `disabled` por padrão. Virar `okay` exige provider
  provado (clock, supply, power-domain, pinctrl, IOMMU — o que o
  bloco consumir), prova executada e, para qualquer passo que toque o
  aparelho, OK explícito nomeando a ação.
- **Nenhum phandle é inventado.** Se o provider não existe ou não
  está provado, a referência não é fabricada para "fazer compilar":
  o nó fica `disabled` e o checker pina esse estado, com teste
  negativo.

Os bindings correspondentes ficam em
`Documentation/devicetree/bindings/` (por exemplo
`mediatek,mt6899-mali.yaml`, `mediatek,mt6899-mtu3.yaml`,
`mediatek,mt6363.yaml`, `mediatek,mt6899-lvts.yaml`,
`xiaomi,rodin.yaml`) e são validados no job de DTBs do CI. O detalhe
de boot e DT está em [subsystems/boot-dt.md](subsystems/boot-dt.md).

## 4. Defconfig fonte única e clang obrigatório

### 4.1 Defconfig

`arch/arm64/configs/rodin_defconfig` é a **fonte única** de
configuração do kernel rodin. Os fragmentos `rodin-73-*.config` no
mesmo diretório documentam recortes por área, mas quem manda é o
defconfig: regen e checkers fail-closed no CI garantem que ele não
diverge silenciosamente — flip de opção sem atualizar a documentação
do subsistema correspondente reprova o run (ver §6).

É o defconfig que arma, por exemplo, `CONFIG_ARCH_MEDIATEK=y`,
`CONFIG_COMMON_CLK_MT6899=y`, `CONFIG_PINCTRL_MT6899=y`,
`CONFIG_USB_MTU3=y` e `CONFIG_DRM_PANTHOR=m` — e que mantém
desligados, de propósito, `# CONFIG_MTK_IOMMU is not set` e
`# CONFIG_DRM_PANFROST is not set` (ver §5). Armar um driver no
defconfig **não** habilita o hardware: o nó continua `disabled` no
DTS até o provider ser provado. Config e status são duas travas
independentes, e as duas precisam abrir.

### 4.2 Clang obrigatório (CFI/SCS)

O build é **clang/lld obrigatório**, com LLVM pinado por major **18**
no CI. O motivo é o defconfig: ele pede CFI (control-flow integrity),
shadow call stack (SCS) e PAC-into-SCS — recursos clang-only. GCC não
é uma alternativa suportada e reprova na guarda do build; não é
preferência de toolchain, é requisito das mitigações habilitadas.

A receita completa, dependências apt/pacman e o caminho offline estão
em [BUILD.md](BUILD.md). Em resumo:

```bash
git clone https://github.com/Deivisan/rodin-arch-kernel-7.3
cd rodin-arch-kernel-7.3
LLVM_SUFFIX=-18 EXPECTED_LLVM_MAJOR=18 JOBS=4 bash scripts/ci/mini-build.sh
```

## 5. Drivers por área

Os drivers do overlay ficam em `drivers/` (e `sound/soc/` para
áudio), espelhando as áreas upstream. A tabela abaixo mapeia cada
área para o seu papel no MT6899/rodin e para o documento do
subsistema, quando existe. Todos seguem o mesmo padrão: esqueleto
fail-closed que valida o contrato e recusa probe até o provider
existir, com o nó correspondente `disabled` no DTS.

| Área | Papel no MT6899/rodin | Doc |
|---|---|---|
| `drivers/clk/` | Clocks do SoC; `mediatek,mt6899-topckgen` é a raiz (`clk-mt6899.c`, mmsys, apmixedsys) | [clocks.md](subsystems/clocks.md) |
| `drivers/pinctrl/` | Pinmux/iocfg/EINT do MT6899 (`mediatek,mt6899-pinctrl`), tabela auditada | [pinctrl.md](subsystems/pinctrl.md) |
| `drivers/iommu/` | SMI/IOMMU (`mediatek,mt6899-smi-common`); fail-closed, `CONFIG_MTK_IOMMU` desligado | [iommu-smi.md](subsystems/iommu-smi.md) |
| `drivers/gpu/` | Display (DSI/DSC MediaTek) e GPU Mali-G720 via Panthor | [gpu.md](subsystems/gpu.md), [display.md](subsystems/display.md) |
| `drivers/usb/` | USB via MTU3 (`mediatek,mt6899-mtu3`) | [usb.md](subsystems/usb.md) |
| `drivers/mfd/` | PMIC MT6363 (e MT6375) como MFD | [charger.md](subsystems/charger.md) |
| `drivers/power/` | Charger/bateria sobre o MT6363 | [charger.md](subsystems/charger.md) |
| `drivers/thermal/` | Thermal LVTS do MT6899 | [termica-lvts.md](subsystems/termica-lvts.md) |
| `drivers/remoteproc/` | SCP (sensorhub) e APU como remoteproc | [sensores.md](subsystems/sensores.md) |
| `drivers/iio/` | Sensores expostos via SCP/sensorhub | [sensores.md](subsystems/sensores.md) |
| `drivers/input/` | Touch (FocalTech/Goodix) e fingerprint | [touch.md](subsystems/touch.md), [fingerprint.md](subsystems/fingerprint.md) |
| `drivers/media/` | Câmera (ISP/seninf) | [camera.md](subsystems/camera.md) |
| `drivers/misc/` | Modem CCCI, connsys, suspend | [modem-ccci.md](subsystems/modem-ccci.md), [suspend.md](subsystems/suspend.md) |
| `drivers/net/` | Wi-Fi/BT via connsys | [wifi-bt.md](subsystems/wifi-bt.md) |
| `drivers/gnss/` | GNSS via connsys | [gps-connsys.md](subsystems/gps-connsys.md) |
| `drivers/nfc/` | NFC | [nfc.md](subsystems/nfc.md) |
| `drivers/ufs/` | UFS (storage) | [ufs.md](subsystems/ufs.md) |
| `drivers/phy/` | PHYs (MIPI D-PHY/TX, xsphy, UFS PHY) | [display.md](subsystems/display.md), [ufs.md](subsystems/ufs.md) |
| `drivers/cpufreq/`, `drivers/pmdomain/` | Cpufreq por hardware, OPP e power domains (scpsys) | [opp-cpufreq.md](subsystems/opp-cpufreq.md) |
| `drivers/leds/`, `drivers/platform/` | LEDs e suporte de plataforma | — |
| `sound/soc/` | Áudio (codec/amp) | [audio.md](subsystems/audio.md) |

O índice completo dos subsistemas está em
[subsystems/README.md](subsystems/README.md). Quatro decisões merecem
destaque porque são as que mais geram confusão:

### 5.1 GPU: Mali-G720 → Panthor, nunca Panfrost

A GPU do MT6899 é uma **Mali-G720, geração Valhall com CSF**
(command stream frontend). O driver mainline dessa geração é o
**Panthor** (`mediatek,mt6899-mali` + `arm,mali-valhall-csf`), e é
ele que o defconfig arma: `CONFIG_DRM_PANTHOR=m` — módulo, nunca
`=y`, enquanto o nó `gpu@13000000` estiver `disabled` sem
clocks/supply/power-domains/OPP. Clock, tensão e power da GPU no
vendor passam por GPUEB/gpufreq, que não foram portados; sem esse
provider, não há flip para `okay`.

**Panfrost nunca**: é o driver da geração JM (job manager), anterior
ao CSF — geração errada para a G720. O defconfig mantém
`# CONFIG_DRM_PANFROST is not set` e o checker pina isso. A Mali tem
MMU própria (com IRQ de MMU) e o nó vendor não declara `iommus`;
portanto nenhum phandle SMI é inventado para a GPU. Detalhe em
[subsystems/gpu.md](subsystems/gpu.md).

### 5.2 USB: MTU3, não DWC3

O controlador USB do MT6899 é o **MTU3** da MediaTek
(`mediatek,mt6899-mtu3`, `CONFIG_USB_MTU3=y`), não um DWC3 da
Synopsys. Portar como DWC3 seria descrever hardware que não existe
no SoC. O driver está armado no defconfig com o nó `disabled`;
enumeração USB não está provada. Detalhe em
[subsystems/usb.md](subsystems/usb.md).

### 5.3 PMIC MT6363

O PMIC principal é o **MT6363**, modelado como MFD em
`drivers/mfd/` (`mt6363-rodin`), com o charger em `drivers/power/`
e o fragmento de placa em `mt6899-mt6363.dtsi` /
`mt6899-charger-battery.dtsi`. É ele quem concentra funções de
alimentação e carregamento que outros blocos consomem como supply —
ou seja, é provider de meio mundo: enquanto o MT6363 não estiver
provado, consumidor nenhum que dependa dos seus supplies pode virar
`okay`. Detalhe em [subsystems/charger.md](subsystems/charger.md).

### 5.4 Sensores via SCP e LVTS sem calibração

Os sensores do aparelho não são lidos diretamente pelo AP: eles
vivem atrás do **SCP** (o coprocessador de sensorhub), exposto como
remoteproc em `drivers/remoteproc/` (`mtk_scp_mt6899`), com mailbox/
rpmsg próprios (`mt6899-scp-rpmsg.dtsi`, `mt6899-scp-sensorhub.dtsi`)
e a superfície de sensores em `drivers/iio/`. Sem SCP provado, não
há sensor — o caminho é sempre via SCP, nunca acesso direto
inventado ao barramento dos sensores. Detalhe em
[subsystems/sensores.md](subsystems/sensores.md).

O thermal é o **LVTS** do MT6899 (`drivers/thermal/mt6899-lvts.c`,
binding `mediatek,mt6899-lvts.yaml`), e ele está **sem calibração**:
os coeficientes de conversão dependem de dados de calibração por
unidade que não foram provados neste port. Sem calibração, leitura
de temperatura não é confiável para decisão de throttling — por isso
o LVTS segue `disabled`/fail-closed e nenhuma política térmica pode
se apoiar nele ainda. Detalhe em
[subsystems/termica-lvts.md](subsystems/termica-lvts.md).

## 6. Como a arquitetura se defende: checkers e CI

A arquitetura acima não é só convenção — ela é executável:

- **Docs de subsistema são células verificadas.** Cada documento em
  [subsystems/](subsystems/README.md) declara três referências
  (compatible, linha de defconfig e teste) que
  `scripts/check-rodin-doc-cells.py`, rodando no CI, valida contra a
  árvore real. Referência quebrada, flip de defconfig sem atualizar
  o doc ou checker fora do CI reprovam o run.
- **CI fail-closed.** Os workflows (guardas, testes, dtbs,
  apply-check, qemu-smoke e build) reprovam na ausência de prova:
  sem script/prova é FAIL, nunca PASS mascarado. O qemu-smoke boota
  a `Image` na machine `virt` até `Run /init` — prova offline de
  boot, não prova de hardware.
- **Teste negativo é parte do contrato.** Os checkers pinam
  compatible/status/providers e o defconfig esperado, incluindo o
  que deve continuar desligado (`CONFIG_MTK_IOMMU`,
  `CONFIG_DRM_PANFROST`, nós `disabled`).
- **Placar só com prova.** Porcentagem offline só sobe com artefato
  integrado + prova executada (CI/build/dtc) + re-auditoria; staging
  não credita e hardware é uma dimensão separada, hoje 0/190. Os
  números atuais estão no [README](../README.md).

## 7. Resumo em uma página

1. **Alvo:** POCO X7 Pro (`rodin`, MT6899, aarch64), Arch Linux ARM,
   Linux 7.3.11 mainline-style, **NAO-FLASHABLE**, HW=0.
2. **Forma:** overlay rodin (DTS + defconfig + drivers + bindings +
   checkers) aplicado sobre upstream v7.3.11 pinado por commit;
   clonar só este repo compila.
3. **DT:** `mt6899.dtsi` (SoC) + `mt6899-rodin.dts` (placa),
   fail-closed, **só `uart0` `okay`**, resto `disabled`, nenhum
   phandle inventado.
4. **Config/toolchain:** `rodin_defconfig` fonte única; clang/lld
   obrigatório por CFI/SCS/PAC-into-SCS, LLVM 18 no CI.
5. **Drivers:** esqueletos fail-closed por área em `drivers/` e
   `sound/soc/`, cada um com doc em [subsystems/](subsystems/README.md).
6. **Decisões que não se negociam:** Mali-G720 → **Panthor, nunca
   Panfrost**; USB **MTU3, não DWC3**; PMIC **MT6363** como provider
   central; sensores **via SCP**; **LVTS sem calibração** não decide
   throttling.
7. **Prova:** checkers + CI fail-closed + QEMU offline. Nada disso é
   prova no aparelho, e nada aqui autoriza flash.

## Veja também

- [README](../README.md) — estado, placar e avisos
- [BUILD.md](BUILD.md) — receita de compilação e caminho offline
- [subsystems/README.md](subsystems/README.md) — índice dos subsistemas
- [subsystems/boot-dt.md](subsystems/boot-dt.md) — boot e device tree
- [subsystems/clocks.md](subsystems/clocks.md) — clocks (topckgen)
- [subsystems/pinctrl.md](subsystems/pinctrl.md) — pinctrl/pinmux
- [subsystems/iommu-smi.md](subsystems/iommu-smi.md) — IOMMU/SMI
- [subsystems/gpu.md](subsystems/gpu.md) — GPU Mali-G720/Panthor
- [subsystems/usb.md](subsystems/usb.md) — USB MTU3
