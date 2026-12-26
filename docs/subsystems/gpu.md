# gpu — rodin MT6899 (Linux 7.3)

Estado: **NAO-FLASHABLE, HW=0.** Este doc so conta como celula da
dimensao doc se `scripts/check-rodin-doc-cells.py`, executado no CI
(job mini), validar as tres referencias abaixo contra a arvore real.
Referencia quebrada, flip de defconfig sem atualizar este doc ou
checker fora do CI reprovam o run.

- compatible: `mediatek,mt6899-mali`
- defconfig: `# CONFIG_DRM_PANFROST is not set`
- teste: `tests/test_check_rodin_gpu_mali_disabled.py`

Nota: Mali sem driver Panfrost armado; GPU nao provada nem offline como funcao.
