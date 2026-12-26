# orch3-01 DSI host retry estreito — staging local, sem push

Base leitura só: `~/workspace/kernel/73-consolidado-local/repo` @
`cce2bc1c282fd886c2bdbe0701851c9f04279640`. Escopo: só
dsi/display/patch0121 (+ PHY DPHY que o 0121 referencia).
**NAO-FLASHABLE, HW=0, tudo `status="disabled"`, zero escrita.**

## Gap label/compatible DPHY: 0121 vs consolidado

| | 0121 (PROPOSTO, base tttt) | consolidado cce2bc1 |
|---|---|---|
| label/nó | `dsiphy0: phy@11e90000` | `mipi_tx_config0: mipi-tx-config0@11e90000` (`mt6899-mipi-dphy.dtsi`) |
| compatible | `mediatek,mt6899-mipi-dphy` | `mediatek,mt6899-mipi-tx` (vendor; único no `of_match` do driver PHY) |
| props | `#phy-cells/#clock-cells=<0>` | + `clock-output-names="mipi_tx0_pll"`, `dispsys-sel-offset=<0x170 0x174>` |
| clocks | nenhum | nenhum **de propósito**: sem provider `clk26m` na 7.3, phandle pendurado quebra dtc (comentário no .dtsi) |
| refs dsi0 | `hs`/`phys` → `<&dsiphy0>` | dsi0 ainda sem clocks/phys (0121 não aplicado), disabled, IRQ GIC_SPI 488 |

Consequência de aplicar o 0121 como está sobre o consolidado:
**dois nós no mesmo reg `0x11e90000`** e `hs`/`dphy` apontando
p/ nó sem driver (`mt6899-mipi-dphy` não bind-a nada; PHY só
aceita `mt6899-mipi-tx` e ainda valida `dispsys-sel-offset`
exato + `devm_clk_get(NULL)`). DSI defer/fail p/ sempre —
fail-closed acidental, não funcional. Label em si não bind-a;
compatible+props são o contrato.

## Correção proposta (patch neste staging)

`0001-dsi0-retarget-hs-dphy-mipi_tx_config0-PROPOSTO.patch` —
amendment ao 0121 antes da regeneração format-patch:
retarget `hs`+`phys` p/ `<&mipi_tx_config0>` e remove o nó
`dsiphy0` duplicado. **Não** adiciona `clocks=<&clk26m>`
(msg do 0121 dizia aplicar junto): só quando o provider
clk26m existir na árvore, senão dtc quebra — gate explícito.
Contexto do patch = hunk do 0121, não do consolidado.
Não aplicar sem revisão + gate 0122 + OK Deivison.

## Fail-closed / zero escrita (verificado)

- DSI `mtk_dsi_mt6899.c`: valida reg `0x1420a000+0x1000`, IRQ>0,
  clocks `engine/digital/hs` + phy `dphy` não-opcionais, depois
  `-ENODEV`. Zero writel/ioremap/clk_prepare/enable/regulator/IRQ.
- PHY `phy-mtk-mipi-dphy-mt6899.c`: valida base/reg/sel-offset/
  clk26m, depois `-ENODEV`; nenhum provider phy/clk registrado.
- `rodin-73-dsi.config`: `# CONFIG_DRM_MEDIATEK_DSI_MT6899 is not set`.

## Teste

`test_orch3_01_dsi_gap.py` — **ALL PASS (45 checks)**: gap na
base, validador do estado corrigido, 12 negativos (ref dsiphy0,
compat mipi-dphy, sem/errado sel-offset, sem clock-output,
status okay, nó duplicado, clk26m pendurado, writel,
clk_prepare, clock opcional, config=y), patch sem okay/clk26m,
zero escrita nos dois drivers.

## Sha256 base (leitura)

```
29989d3f9b4c2d76784dad9854598d7ab3e2c69df704acf338a1a976fd4a7210  patches/rodin/0121-...-PROPOSTO.patch
8c17a54695ccd55b44f7df68863fe9a2a15c25a0ddb90c87354fd7dc726400b8  arch/.../mt6899-mipi-dphy.dtsi
36dcf1c4bc036fa87ca9f408b7488f6ed63c1741e3d65642e24ca2713ef18dbd  arch/.../mt6899-rodin.dts
eb11417f28b6bdf6a83312de065ecf863b9b1fdecf28c3d3c685189bf1b6f11a  drivers/gpu/drm/mediatek/mtk_dsi_mt6899.c
dd3c80a47cc7dae8a9fb3473735eff3d8cf497ab1534d500dce861a9a235aaa9  drivers/phy/mediatek/phy-mtk-mipi-dphy-mt6899.c
```
Staging: ver `SHA256SUMS`. Sem push, sem commit, base intacta.
