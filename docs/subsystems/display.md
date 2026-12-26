# display — rodin MT6899 (Linux 7.3)

Estado: **NAO-FLASHABLE, HW=0.** Este doc so conta como celula da
dimensao doc se `scripts/check-rodin-doc-cells.py`, executado no CI
(job mini), validar as tres referencias abaixo contra a arvore real.
Referencia quebrada, flip de defconfig sem atualizar este doc ou
checker fora do CI reprovam o run.

- compatible: `mediatek,mt6899-dsi`
- defconfig: `CONFIG_DRM_MEDIATEK=m`
- teste: `tests/test_check_drm_pipeline_disabled.py`

Nota: DSI/painel disabled; DRM generico modular nao e display funcionando no rodin.
