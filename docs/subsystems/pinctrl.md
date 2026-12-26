# pinctrl — rodin MT6899 (Linux 7.3)

Estado: **NAO-FLASHABLE, HW=0.** Este doc so conta como celula da
dimensao doc se `scripts/check-rodin-doc-cells.py`, executado no CI
(job mini), validar as tres referencias abaixo contra a arvore real.
Referencia quebrada, flip de defconfig sem atualizar este doc ou
checker fora do CI reprovam o run.

- compatible: `mediatek,mt6899-pinctrl`
- defconfig: `CONFIG_PINCTRL_MT6899=y`
- teste: `tests/test_pinctrl_mt6899.py`

Nota: Pinctrl MT6899 com tabela pinmux auditada; drive de pino em HW nao provado.
