# charger — rodin MT6899 (Linux 7.3)

Estado: **NAO-FLASHABLE, HW=0.** Este doc so conta como celula da
dimensao doc se `scripts/check-rodin-doc-cells.py`, executado no CI
(job mini), validar as tres referencias abaixo contra a arvore real.
Referencia quebrada, flip de defconfig sem atualizar este doc ou
checker fora do CI reprovam o run.

- compatible: `mediatek,mt6375-chg`
- defconfig: `CONFIG_MFD_MT6375_RODIN=m`
- teste: `tests/test_mt6375_rodin_charger.py`

Nota: MT6375 so esqueleto fail-closed modular; nenhuma atuacao de carga autorizada.
