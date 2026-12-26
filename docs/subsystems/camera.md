# camera — rodin MT6899 (Linux 7.3)

Estado: **NAO-FLASHABLE, HW=0.** Este doc so conta como celula da
dimensao doc se `scripts/check-rodin-doc-cells.py`, executado no CI
(job mini), validar as tres referencias abaixo contra a arvore real.
Referencia quebrada, flip de defconfig sem atualizar este doc ou
checker fora do CI reprovam o run.

- compatible: `mediatek,mt6899-camisp`
- defconfig: `# CONFIG_VIDEO_MTK_CAMSYS is not set`
- teste: `tests/test_rodin_camera_disabled.py`

Nota: CamISP/seninf sem camsys armado; sensor e ISP nao provados.
