# touch — rodin MT6899 (Linux 7.3)

Estado: **NAO-FLASHABLE, HW=0.** Este doc so conta como celula da
dimensao doc se `scripts/check-rodin-doc-cells.py`, executado no CI
(job mini), validar as tres referencias abaixo contra a arvore real.
Referencia quebrada, flip de defconfig sem atualizar este doc ou
checker fora do CI reprovam o run.

- compatible: `xiaomi,touch-spi`
- defconfig: `CONFIG_TOUCHSCREEN_FOCALTECH_FT3683G=m`
- teste: `tests/test_touch_node.py`

Nota: Touch dual-source no mesmo no SPI; IRQ storm do 6.6 segue como gate antes de qualquer okay.
