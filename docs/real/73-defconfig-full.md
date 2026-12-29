# Defconfig completo rodin 7.3 — NAO-FLASHABLE, HW=0

`arch/arm64/configs/rodin_defconfig` deixou de ser o fragmento mínimo de
54 linhas da lane CI e virou defconfig seed completo: **2300 linhas,
2078 símbolos** (medido; não é savedefconfig canônico — pins fail-closed
das lanes entraram depois do round-trip original). Sem flash/reboot/UFS, sem prova
de hardware — número do placar não move por isto.

## Como foi gerado (reprodutível)

Seed, nesta ordem (última ocorrência vence, dedup por símbolo):

1. `arch/arm64/configs/defconfig` da árvore Linux 7.3.11 (1979 linhas) —
   base upstream completa.
2. `gki_defconfig` vendor 6.6 (794 linhas, `kernel-6.6/arch/arm64/configs/`
   no rodin-build da maquina de build local) — a base que o vendor realmente usa
   (`build.config`: `DEFCONFIG_OVERLAYS="rodin.config"` sobre GKI).
3. `rodin.config` vendor (93 linhas,
   `kernel_device_modules-6.6/kernel/configs/`) — overlay do aparelho.
4. Fragmento rodin real: `ARCH_MEDIATEK`, `NR_CPUS=8`, serial MT6577,
   watchdog Mediatek, UFS/MMC/USB-MTU3/XSPHY/TPHY, DRM Mediatek +
   SimpleDRM, I2C/SPI MT65XX, NFC NXP NCI, touch Goodix, gauge BQ27XXX,
   charger BQ25980, RTC MT6397, F2FS/ext4/vfat, cfg80211/mac80211,
   systemd (cgroups/namespaces/seccomp/devtmpfs/tmpfs), EFI stub.

Cortes deliberados sobre o seed:

- Só `CONFIG_ARCH_MEDIATEK=y` entre os ~53 SoCs arm64 do defconfig
  upstream; os outros `ARCH_*=y` saem (defconfig de aparelho, igual ao
  vendor — não é config genérica multi-SoC).
- Arch userspace, não Android: binder IPC/binderfs desligados.
- Sem sanitizer/debug pesado de GKI: KASAN, UBSAN, PAGE_OWNER e
  debug-info desligados (`DEBUG_INFO_NONE=y`).
- `CONFIG_LSM` sem o `baseband_guard` vendor (não existe upstream);
  lista upstream restante mantida.
- `CONFIG_LOCALVERSION="-rodin-7.3-nao-flashable"` (o `-rodin-dev1`
  vendor e o KSU/SUSFS do rodin.config não entram).

Resolução na maquina de build local (diretório de build não versionado, worktree limpa
da árvore 7.3 pinada, `O=` fora da árvore, LLVM=1, nice 10):

```sh
make O=out ARCH=arm64 LLVM=1 olddefconfig   # seed -> .config
make O=out ARCH=arm64 LLVM=1 savedefconfig  # .config -> defconfig
# round-trip: defconfig salvo como seed de novo
make O=out2 ARCH=arm64 LLVM=1 olddefconfig
diff out/.config out2/.config               # identico
```

## Números medidos

- Seed deduplicado: 2602 símbolos; pedidos `CONFIG_*=`: 2443.
- Allowlist do resolvido atual: **1465 `=y`, 135 `=m`** (snapshot
  medido; regen do resolvido na árvore pinada segue pendente e o
  gate `scripts/check-rodin-defconfig-baselines.py` confere este
  claim contra a allowlist, sem provar o regen).
- `savedefconfig` histórico do round-trip original: 1451 linhas; não
  descreve o arquivo atual (seed com pins), sha omitido p/ não virar
  claim falso.
- Round-trip: `.config` idêntico byte a byte.
- Objetos do CI mini-build compilam com esta config na maquina de build local:
  `8250_mtk.o`, `mtk_wdt.o`, `ufs-mediatek.o`, `phy-mtk-xsphy.o`
  (rc=0, `-j4` nice 10). O CI continua fail-closed: todo símbolo do
  defconfig tem que sobreviver ao Kconfig vanilla 7.3.11 — por isso
  nenhum símbolo só-da-árvore-local (clk/pinctrl mt6899 skeleton) entra.
- `CONFIG_MEDIATEK_WATCHDOG=y` vai explícito no cabeçalho: é default do
  Kconfig (savedefconfig omite), mas o teste/CI da lane CI exigem a
  linha; ela confere com o `.config` resolvido.

## O que caiu do seed (1051 símbolos) — e por quê

Descartado/alterado pelo Kconfig 7.3.11, sem silêncio: a lista completa
ficou em `dropped.txt` no diretório de build da maquina de build local. Categorias:

- **Outros SoCs**: drivers QCOM/Samsung/Apple/Rockchip/etc. do defconfig
  arm64 genérico (depends de `ARCH_*` desligado) — maior fatia.
- **Vendor/Android sem upstream**: hooks Android, `ANDROID_*` de
  configfs, símbolos Xiaomi/MediaTek de device-modules.
- **rodin.config vendor: 82 de 84 pedidos não existem upstream.**
  Sobrevivem só `CONFIG_NFC=y` e `CONFIG_I2C_CHARDEV=y`. Caem, entre
  outros: painéis O10 DSC (`DRM_PANEL_O10_*`), `MI_DISP_*`, charger
  BQ25985 (upstream tem BQ25980, ligado no fragmento), gauge
  `XMEXT_TI_GAUGE`, NFC NXP vendor (`NFC_NXP_I2C` → upstream
  `NFC_NXP_NCI_I2C`), fingerprint Xiaomi, touch FocalTech/Goodix-BRL
  vendor (upstream `TOUCHSCREEN_GOODIX`), smartpa AW882XX, câmera
  imgsensor custom, UFS Xiaomi FFU/FBO, KSU/SUSFS inteiro.
  Cada um desses é um port de driver futuro, não um símbolo a fingir.
- **Promptless/select**: símbolos que o Kconfig seleciona sozinho
  (timer, GIC, pinctrl core) não vão no defconfig; o CI confere os
  selects esperados no `.config`.

## Limites honestos

- Completo ≠ provado: HW=0, NAO-FLASHABLE. Drivers mt6899 de
  clock/pinctrl/display/modem/câmera/áudio seguem sem port upstream;
  a config liga a infraestrutura Mediatek que existe e deixa o resto
  fora em vez de inventar símbolo.
- Módulos do seed: herdado de GKI+arm64 defconfig. Enxugar módulo a módulo
  é trabalho de bring-up com prova, não de chute nesta lane.
- Quando clk/pinctrl mt6899 entrarem na árvore pinada do CI, os
  símbolos deles entram aqui pelo mesmo processo seed→olddefconfig→
  savedefconfig, nunca editando o savedefconfig na mão.
