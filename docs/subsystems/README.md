# Docs por subsistema — rodin MT6899 (Linux 7.3)

Estado global: **NAO-FLASHABLE, HW 0/190.** Nenhum documento desta
pasta é prova em hardware, e nenhum autoriza flash, reboot, escrita
em UFS ou qualquer atuação no aparelho. O que existe aqui é estado
offline auditável: device tree, defconfig, drivers (ou a ausência
deles) e testes que rodam sem o aparelho.

## Como ler estes documentos

Esta pasta tem 22 documentos de subsistema. Destes, 21 são células
da dimensão doc e 1 é especificação/gate (ver o fim desta página).

Papel sozinho não conta. Cada um dos 21 documentos só conta como
célula provada se `scripts/check-rodin-doc-cells.py`, executado no CI
(`ci-guardas`), validar contra a árvore real o trio que o documento
pina:

- **compatible** — existe de verdade num DTS/DTSI MediaTek ou binding;
- **defconfig** — a linha exata existe verbatim em
  `arch/arm64/configs/rodin_defconfig` (inclusive
  `# CONFIG_X is not set`: estado fail-closed também é artefato, e
  flip de defconfig sem atualizar o documento reprova o checker);
- **teste** — o arquivo citado existe e tem assertivas reais.

Compatible, defconfig e teste são distintos entre subsistemas, sem
double-count de célula. Referência quebrada, flip sem atualizar o
documento ou checker fora do CI reprovam o run. Para rodar local:
`python3 scripts/check-rodin-doc-cells.py`.

A nota no fim de cada documento é o estado honesto do subsistema:
desarmado, `disabled`, esqueleto que recusa probe ou não provado.
Configuração `=y`/`=m` no defconfig, sozinha, nunca significa
subsistema funcionando no aparelho.

## Índice

### Base da plataforma

- [boot-dt.md](boot-dt.md) — board `xiaomi,rodin`; boot offline
  provado por Image+DTB/QEMU, console no aparelho sem prova.
- [clocks.md](clocks.md) — topckgen do MT6899 como raiz de clocks;
  provider parcial não autoriza flip de consumidor.
- [pinctrl.md](pinctrl.md) — pinctrl MT6899 com tabela pinmux
  auditada; drive de pino em hardware não provado.
- [iommu-smi.md](iommu-smi.md) — SMI/IOMMU fail-closed: sem provider
  provado, nenhum consumidor DMA deve armar.
- [opp-cpufreq.md](opp-cpufreq.md) — cpufreq-hw modular;
  frequências reais no aparelho não medidas.
- [suspend.md](suspend.md) — PSCI descrito, suspend desarmado no
  defconfig; resume não provado.

### Display, GPU e entrada

- [display.md](display.md) — DSI/painel `disabled`; DRM genérico
  modular não é display funcionando no rodin.
- [gpu.md](gpu.md) — Mali-G720 é Valhall CSF: o driver é o Panthor,
  nunca o Panfrost; nó `disabled` sem clocks/supply/power-domains/
  OPP, GPUEB não portado.
- [touch.md](touch.md) — touch dual-source no mesmo nó SPI; o IRQ
  storm conhecido segue como gate antes de qualquer `okay`.

### Conectividade

- [modem-ccci.md](modem-ccci.md) — CCCI `disabled` e stack WWAN
  desarmada; modem não prova nada offline.
- [wifi-bt.md](wifi-bt.md) — Wi-Fi/BT do combo connsys sem cfg80211
  armado; firmware não carregado.
- [gps-connsys.md](gps-connsys.md) — GPS vive no combo connsys, sem
  nó/reg/IRQ próprios; provider desarmado.
- [usb.md](usb.md) — MTU3 armado no defconfig com nó `disabled`;
  enumeração USB não provada.
- [nfc.md](nfc.md) — NFC genérico modular com esqueleto de driver
  que recusa probe; transação NFC e eSE não provados.

### Câmera, sensores e áudio

- [camera.md](camera.md) — CamISP/seninf sem camsys armado; sensor
  e ISP não provados.
- [sensores.md](sensores.md) — sensorhub via SCP desarmado; leitura
  de sensor em hardware não provada.
- [audio.md](audio.md) — AFE MT6899 desarmado; playback proibido
  sem OK nomeado.

### Energia, térmica e armazenamento

- [charger.md](charger.md) — MT6375 só como esqueleto fail-closed
  modular; nenhuma atuação de carga autorizada.
- [termica-lvts.md](termica-lvts.md) — LVTS sem driver térmico
  armado; calibração e cooling não provados em hardware.
- [ufs.md](ufs.md) — UFS MediaTek desarmado, com bindings
  disabled-only e gate próprio; escrita em UFS/GPT proibida sem OK
  nomeado.

### Biometria

- [fingerprint.md](fingerprint.md) — sensor Goodix descrito e TEE
  desarmado; enroll e biometria não autorizados.

## Especificação/gate (fora das 21 células)

- [fingerprint-xiaomi-spi-tee.md](fingerprint-xiaomi-spi-tee.md) —
  o 22º documento da pasta, fora do `EXPECTED` do checker de células:
  fixa o que se sabe do módulo vendor de fingerprint como dado de
  oráculo, o que é desconhecido (sem inventar) e o gate fail-closed
  que impede blob ou módulo vendor de entrar na árvore sem lane
  revisada e OK nomeado. Sensor segue `disabled`, NO ENROLL.
