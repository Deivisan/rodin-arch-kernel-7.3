# gps-connsys — rodin MT6899 (Linux 7.3)

Estado: **NAO-FLASHABLE, HW=0.** Este doc so conta como celula da
dimensao doc se `scripts/check-rodin-doc-cells.py`, executado no CI
(job mini), validar as tres referencias abaixo contra a arvore real.
Referencia quebrada, flip de defconfig sem atualizar este doc ou
checker fora do CI reprovam o run.

- compatible: `mediatek,mt6899-consys`
- defconfig: `# CONFIG_MTK_CONNSYS_MT6899 is not set`
- teste: `tests/test_check_rodin_gps_connsys.py`

Nota: GPS vive no combo connsys, sem no/reg/IRQ proprios; provider desarmado.
