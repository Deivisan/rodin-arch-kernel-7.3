# Orch3-07 defconfig display/touch — fonte única, NAO-FLASHABLE

Local, sem push. Base consolidada `cce2bc1`, branch
`orch3-07-defconfig-local`, staging
`~/workspace/kernel/orch73/orch3-lanes2/07-defconfig/`.

## Conflito resolvido

`rodin_defconfig` trazia `CONFIG_TOUCHSCREEN_GOODIX=y` (herança do
seed GKI): driver I2C gt9xx upstream, **não** é a peça do rodin
(GT9916R em SPI1) e era o único touch built-in, contra a política
module-only (IRQ storm GPIO9 — controller que storma tem que
descarregar sem reboot). Agora: `# CONFIG_TOUCHSCREEN_GOODIX is not
set` + `# CONFIG_TOUCHSCREEN_GOODIX_BERLIN_I2C is not set` explícitos
no cabeçalho (savedefconfig omitiria o default `n`; o CI fail-closed
confirma o off no `.config`), `TOUCHSCREEN_GOODIX_BERLIN_SPI=m`
mantido no corpo. Nenhum `TOUCHSCREEN_*=y` resta nas duas fontes.

## Fonte única

- `arch/arm64/configs/rodin_defconfig` — única fonte do CI, só
  vanilla 7.3.11 (+ exceções de cabeçalho clk/pinctrl/touch-off).
  1482 linhas, 1339 linhas `CONFIG_*` após esta lane.
- `arch/arm64/configs/rodin-73-display-touch.config` — único
  fragmento display/touch: locais `FT3683G=m`, `AW21024=m`,
  `DRM_MEDIATEK_DSI_MT6899` off, `PHY_MTK_MIPI_DPHY_MT6899` off +
  espelho dos compartilhados vanilla.
- Removidos (substituídos, checker barra retorno):
  `rodin-73-{dsi,focal3683g,goodix-gt9916r,mipi-dphy,mipi-pll,
  touch-focaltech,aw21024}.config`. Testes que liam três deles
  (focal3683g/mipi-dphy/aw21024) apontam pro fragmento único.
- Promptless/select (`GOODIX_BERLIN_CORE`, `GENERIC_PHY*`) sem linha
  direta nas duas fontes.

## Checker + testes

`scripts/check_defconfig_display_touch.py` (fail-closed): duplicado,
touch `=y`, Goodix legado ligado (`y` ou `m`), BERLIN_I2C ligado,
local no defconfig, fragmento substituído de volta, promptless
direto, divergência entre fontes, símbolo fora do contrato.
`tests/test_defconfig_display_touch.py`: 1 positivo na árvore real +
10 negativos por mutação. Rodada da lane: 33 testes OK (novos +
focal3683g + mipi-dphy + aw21024 + ci-defconfig).

## Limite honesto

Edição manual no defconfig, sem re-prova de round-trip
`olddefconfig→savedefconfig` nesta VM (árvore pinada vive no
local build machine/CI): as duas linhas `is not set` são estáveis no
`olddefconfig` e verificadas pelo mini-build; ao consolidar, regerar
seed→olddefconfig→savedefconfig na maquina de build local e atualizar
contagens/sha em `73-defconfig-full.md`. HW=0, DTS segue disabled,
nada aqui autoriza flash/probe.
