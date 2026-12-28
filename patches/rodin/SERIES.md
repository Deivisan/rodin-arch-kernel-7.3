# Série real 0001–0136 — rodin (MT6899) sobre Linux 7.3.11

> Atualização 2026-12-27: a série atual tem **136 patches**
> (0001–0136; arquivo `series` com 136 linhas, conferido na main).
> O texto de proveniência abaixo descreve a importação original
> até 0122 e os hashes pinados daquela época — não é a contagem atual.

**NAO-FLASHABLE.** Zero flash/reboot/UFS/GPT. Nenhum flip de
`status="okay"` sem gate do bloco + OK explícito do Deivison,
1 bloco por boot de teste. HW provado nesta série: **0**.

Importado em 2026-12-26 (lane 7.3 real A) da fonte na maquina de build local
(ponte `bloco-mmmm-73-consolidacao`, `bloco-tttt-73-enable`,
`bloco-mmmm2-73-enable2`), hashes conferidos contra os
`SHA256SUMS` de origem (18/18 OK antes da regeneração 0119+).

## Cadeia pinada (hashes exatos, medidos na fonte)

| Ponto | Commit |
|---|---|
| Linux 7.3.11 upstream (stable) | `5e357b17c0c27529e0b1b9f1cf9abac3050b4d6f` |
| Série 0001–0104 aplicada (base kk-stage16) | `62c5f01a150fab1e6f27e62a93a807602b4e2aa8` |
| + 0105–0112 (mmmm-consolidacao) | `48245b351f5a906e708a84b6ff69c35ec0a95ec0` |
| + 0113–0118 (tttt enable gradual PROPOSTO) | `c5573e09d77f6fdc387ba5bb6071538d125330d4` |
| + 0119–0122 regenerados (B7 display PROPOSTO) | `396f12256d180d55f50ec09083c63428e405be1f` |

Total na importação original: 122 commits sobre o 7.3.11. A série
0001–0122 daquela importação está nesta pasta (arquivo `series`, hashes em
`SHA256SUMS`): 0001–0104 importados em 2026-12-26 de
`docs/linux-7.3-stage16/patches` da fonte interna nao publica
(commit `d7bfa98e7e28de8fa5e48845b00285229a423dcb`),
104/104 SHA256 conferidos contra o `SHA256SUMS` de origem
antes da cópia, todos com `diff --git` (format-patch real);
a cover letter 0000 ficou fora. Aplicação: `git am` na ordem
do `series` sobre o 7.3.11 pinado acima.

Árvore 7.3.11 localizada na maquina de build local em
`muse-builds/linux-7.3` (Makefile VERSION=7 PATCHLEVEL=3
SUBLEVEL=11, remote kernel.org stable, HEAD de trabalho com
7 commits mt6899 sobre `5e357b17c`) e a cadeia completa nas
worktrees NVMe `mmmm-consolidacao/wt` / `tttt-enable/wt`.

## Série (ordem de aplicação = arquivo `series`)

- 0001–0104 stage16 (base kk-stage16 `62c5f01a`): bindings e
  drivers mt6899 (spmi, clk topckgen/apmixedsys, pinctrl,
  ufs, usb mtu3, gpu panthor, display/thermal/touch guards),
  DTS `mt6899-rodin.dts` majoritariamente disabled e
  `rodin_73_defconfig`. Sem flip de HW nesta importação.

- 0105–0112 consolidação: cgroup v2, CONFIG-SEGURA, crypto CE
  AES/CCM/GHASH, ssusb completo disabled (DT vivo HH97),
  module unload/decompress, tickless, reserved-memory real,
  consys/wifi reserved labels. DTS: 1 okay (uart0) ao fim.
  Gates de origem: checkpatch --strict 0/0/0, Image+dtbs rc0,
  dtbs_check rc0, QEMU 2/2 PASS (recibo mmmm).
- 0113–0118 enable gradual PROPOSTO (nada flipado em HW):
  B1 clocks, B2 pinctrl+eint, B3 spmi+regulators, B4 UFS,
  B5 USB gate sem flip, B6 SMI/IOMMU disp. DTS proposto:
  20 okay / 88 disabled. Gates de origem: apply 6/6,
  checkpatch --strict 0/0/0, dtc PASS (recibo tttt).
- 0119–0122 display/DSI B7 PROPOSTO, nós disabled:
  B7a syscons (mmsys0/1, ovlsys, hfrpsys), B7b pipeline
  (mutex/ovl0-2l/dsc0), B7c dsi0 completo (IRQ 488, clocks,
  phys, supplies panel@0), B7 gate sem flip.

## Regeneração 0119–0122 (2026-12-26)

Os originais eram manuscritos **sem cabeçalho `diff --git`** e
não aplicavam (`git am` rc128). Foram regenerados via
`format-patch` real aplicando as linhas `+` verbatim nos
anchors do DTS em `c5573e09d`, com 2 desvios documentados:
indent com tabs (checkpatch) e `#clock-cells = <0>` no
`dsiphy0` (0121, fix do warning dtc `clocks_property` do
clock hs). SHA256 originais: 0119 `83d76ed1…`, 0120
`e625c03d…`, 0121 `ed7d116e…`, 0122 `af084af3…` (completos
no recibo mmmm2); os regenerados estão em `SHA256SUMS`.

Gates medidos nesta lane (local build machine, flock build-lock,
`nice -n 10 -j12`, sem compilar na VM):
- `git am`/apply da cadeia até 0122: PASS (122 commits).
- checkpatch --strict 0119–0122: 0 errors/0 warnings/0 checks.
- `rodin_73_defconfig` + `dtbs`: rc0; `mt6899-rodin.dtb`
  31255 B, sha256
  `64497f7353255e531fe246874a54e03f567d3d6aa26d41c775798332856798be`.
- Único warning dtc: `interrupts_property` do RTC
  (pré-existente, anterior a esta série).
- DTS final: 20 okay / 95 disabled (nenhum flip novo).

## Não provado

Nada em hardware. Display segue sem driver mt6899-dsi/disp
upstream, painel O10 sem timings/DSC extraídos, USB B5
bloqueado (xsphy/typec/extcon). Placar não sobe com esta
importação: só prova HW + offline conta.

## Prefixo 0123–0126 (lane 02 metodologia, 2026-12-26)

0123 goodix cortado p/ só `spi_device_id` (binding/of_match já
em 0019/0020, integral não aplicava); 0124 storm guard; 0125
fix oscillation (era 0126, "Apply after 0124"); 0126 pci (era
0125). `series`/`SHA256SUMS` = 126, checker
`scripts/check_series.py patches/rodin` PASS errors=0.
0127 pmdomain (lane 09) saiu da quarentena na lane 23: dividido em
0127 (header `mt6899-pm-domains.h` + IDs no binding da serie) +
0128 (registro SCPSYS/HFRPSYS, antigo 0127 renumerado), format-patch
real, `git am` 0001-0128 PASS sobre 7.3.11 pinado e
`mtk-pm-domains.o` compila (local build machine, nice10 -j12). Series/SHA256SUMS
= 128. Divida registrada: o header in-tree (lane 09) usa binding
`mediatek,mt6899-power.h`, a serie usa `mt6899-power.h` (0064);
reconciliar nome e lane propria. NAO-FLASHABLE HW=0.
0129 touch goodix-0129 (regen contra c0393a9): storm probe
candidato3 port166 (probe=2, cap 4000ms, sem latch, ~0,5 IRQ/s
a 135/s, recuperacao <=4s) sobre 0124+0125; series/SHA256SUMS
= 129. DT disabled, BERLIN_SPI=m, HW=0, NAO-FLASHABLE.
0132 fingerprint (lane 09 noite-0753): patch primario do
subsistema fingerprint (goodix touch 0123-0125/0129 nao conta),
disabled-only/no-enroll: bindings xiaomi,xiaomi-fp +
mediatek,goodix-fp (status const disabled), dtsi com os 3 nos
disabled (sem include no DTS da serie ate reconciliar labels
spi1/spi3 do 0088 com spi2@11012800) e skeleton fail-closed
rodin-fingerprint no Kconfig/Makefile do input, default n, gate
sem caminho de sucesso. Gate patch-subsistema da CI ganha
fingerprint (16->20 com camera/nfc/wifi-bt). NAO-FLASHABLE HW=0, sem enroll/flash/reboot/UFS.
0130 camera (lane 07 noite-0753): cria mt6899-camera.dtsi
verbatim do overlay (9 nos seninf/camisp/cam-raw disabled,
sem clocks/power/iommu/sensor) + include no mt6899-rodin.dts;
series/SHA256SUMS = 130, gate camera na ci-apply-check com
mutacao P5. HW=0, NAO-FLASHABLE.
0131 nfc (lane 08 noite-0753): skeleton fail-closed disabled-only
verbatim da arvore, sem bind eSE/chip. 0133 wifi-bt (lane 10):
skeleton fail-closed + wiring pais mediatek, fragmento off.
series/SHA256SUMS/manifesto/renumeracao = 133. Gate
patch-subsistema 20/21 (so modem-ccci sem primario).
NAO-FLASHABLE HW=0.
0134 modem-ccci (lane 04 noite-1035): patch primario da ultima
celula sem primario -- pais drivers/misc/mediatek/ novos +
wiring em drivers/misc, ccci/{Kconfig,Makefile} (bool, sem
default, descida obj-$(CONFIG_MTK_CCCI_MT6899)), .c/.h, dtsi e
binding verbatim da main, fragmento skeleton pinado not-set.
Gate patch-subsistema 21/21. NAO-FLASHABLE HW=0, sem flip.
0135 ccci guardas probe/janelas MT6899 (espelho lane 06-modem-ccci
sobre o 0134: stage negativo fora de [0, NR_STAGES) vira "unknown",
tabela de janelas sem consumidor marcada). 0136 wifi-bt firmware/
WMT guard (sobre o 0133; renumerado de 0135, ja ocupado pelo guard
CCCI). series/SHA256SUMS = 136; cabecalho deste manifesto conferido
contra a series pelo checker (divergencia 134 vs 136 reprova).
NAO-FLASHABLE HW=0, sem flip.
