# clk/pinctrl MT6899 no defconfig/Image — NAO-FLASHABLE, HW=0

Liga os drivers reais das lanes `swarm/73-real-clk-driver` e
`swarm/73-real-pinctrl-driver` no build da lane
`swarm/73-real-ci-defconfig`, built-in:

- `rodin_defconfig`: `CONFIG_COMMON_CLK_MT6899=y` e
  `CONFIG_PINCTRL_MT6899=y` (nao `=m`: linkam no `Image`).
- Fragmentos `drivers/clk/mediatek/Kconfig.mt6899` e
  `drivers/pinctrl/mediatek/Kconfig.mt6899` (+ `Makefile.mt6899`)
  sao injetados pelo `scripts/ci/mini-build.sh` na arvore pinada
  v7.3.11, antes do `endmenu`, de forma idempotente e fail-closed.
- Correcao de fiacao: `COMMON_CLK_MT6899` faz
  `select COMMON_CLK_MEDIATEK`. O fragmento original usava
  `depends on COMMON_CLK_MEDIATEK`, mas esse simbolo e promptless:
  sem select ele nunca liga e o objeto nunca linka.
- O mini-build compila os dois objetos, compila o `Image`, exige
  `clk_mt6899_top_probe` e `mt6899_pinctrl_probe` no `System.map`
  e reprova se aparecer `.ko` de qualquer um dos dois.

Seguranca: registro apenas. Os nos DTS de clock
(`mt6899-clocks.dtsi`) e pinctrl seguem `status = "disabled"`, os
parents apmixedsys nao foram portados e o probe do pinctrl recusa
com `-ENODEV` mesmo se o no for flipado. Nada proba, nenhum pino e
muxado, nenhum clock e selecionado. Flip so com PLL/pin-table
portados, medidos e OK explicito do Deivison. Sem flash/reboot/UFS.
