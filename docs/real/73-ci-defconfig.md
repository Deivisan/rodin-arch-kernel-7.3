# 7.3 real: defconfig rodin + CI mini-build fail-closed

NAO-FLASHABLE, HW=0. Sem flash/reboot/UFS. Branch
`swarm/73-real-ci-defconfig`.

## O que entrou (real, nao papel)

- `arch/arm64/configs/rodin_defconfig` — defconfig consumivel por
  `make ARCH=arm64 rodin_defconfig` na arvore pinada v7.3.11
  (`5e357b17c0c27529e0b1b9f1cf9abac3050b4d6f`, hash conferido no clone).
- `arch/arm64/boot/dts/mediatek/mt6899-rodin.dts` — DT minimo, so
  `uart0` okay (GIC 0x0c400000, timer 13 MHz, uart 0x11001000 SPI 761,
  watchdog 0x1c00b000 disabled; valores do DTB vendor via blueprint
  24/12). `memory`/reserved-memory do LK nao medidos: omitidos, nao
  boota aparelho.
- `scripts/ci/mini-build.sh` + `.github/workflows/mini-build.yml` —
  CI fail-closed: `permissions: contents: read`, checkout/cache
  pinados por SHA, `persist-credentials: false`, nenhum mascaramento
  de rc. O qemu-smoke falso (`-kernel /dev/null`) foi removido.
- `tests/test_73_real_ci_defconfig.py` — guarda dos arquivos reais.

## Correcoes que o Kconfig real impoe ao desenho w1/w13

Conferido no Kconfig v7.3.11: `SERIAL_8250_MTK` e `MTK_WATCHDOG` nao
existem upstream (sao `SERIAL_8250_MT6577` e `MEDIATEK_WATCHDOG`);
`PINCTRL_MEDIATEK`/`COMMON_CLK_MEDIATEK` sao promptless selecionados
pelo driver por-SoC, e nao ha `PINCTRL_MT6899` nem clk-mt6899
upstream — fora do defconfig ate o driver existir. `MTK_TIMER` vem
de `select` do `ARCH_MEDIATEK` e o CI confere a presenca.

## Como o CI prova (job kernel-mini)

1. Fetch depth-1 da arvore pelo pin e confere o hash exato.
2. Overlay de defconfig+DTS sobre a arvore (some quando houver
   import/submodule) e `rodin_defconfig`.
3. Todo simbolo pedido tem que estar identico no `.config` gerado;
   simbolo descartado pelo Kconfig derruba o job.
4. Compila 4 objetos reais AArch64: `8250_mtk.o`, `mtk_wdt.o`,
   `ufs-mediatek.o`, `phy-mtk-xsphy.o`.
5. Compila `mt6899-rodin.dtb` (dtc do kernel), decompila e exige
   exatamente 1 `status = "okay"` (uart0).
6. `checkpatch.pl --no-tree --strict` no DTS.

Rodar local: `bash scripts/ci/mini-build.sh` (precisa
`gcc-aarch64-linux-gnu`, `dtc`, `bc`, `bison`, `flex`, `libssl-dev`,
`libelf-dev`). Nao compila Image nem gera boot.img.
