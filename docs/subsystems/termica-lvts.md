# termica-lvts — rodin MT6899 (Linux 7.3)

Estado: **NAO-FLASHABLE, HW=0.** Este doc so conta como celula da
dimensao doc se `scripts/check-rodin-doc-cells.py`, executado no CI
(job mini), validar as tres referencias abaixo contra a arvore real.
Referencia quebrada, flip de defconfig sem atualizar este doc ou
checker fora do CI reprovam o run.

- compatible: `mediatek,mt6899-lvts`
- defconfig: `# CONFIG_MTK_MT6899_LVTS_THERMAL is not set`
- teste: `tests/test_lvts_mt6899.py`

Nota: LVTS sem driver termico armado; calibracao/cooling nao provados em HW.
