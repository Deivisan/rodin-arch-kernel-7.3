# clocks — rodin MT6899 (Linux 7.3)

Estado: **NAO-FLASHABLE, HW=0.** Este doc so conta como celula da
dimensao doc se `scripts/check-rodin-doc-cells.py`, executado no CI
(job mini), validar as tres referencias abaixo contra a arvore real.
Referencia quebrada, flip de defconfig sem atualizar este doc ou
checker fora do CI reprovam o run.

- compatible: `mediatek,mt6899-topckgen`
- defconfig: `CONFIG_COMMON_CLK_MT6899=y`
- teste: `tests/test_73_clk_pinctrl_image.py`

Nota: Topckgen e a raiz de clocks do MT6899; provider parcial nao autoriza flip de consumidor.
