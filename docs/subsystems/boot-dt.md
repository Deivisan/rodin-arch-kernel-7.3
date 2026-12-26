# boot-dt — rodin MT6899 (Linux 7.3)

Estado: **NAO-FLASHABLE, HW=0.** Este doc so conta como celula da
dimensao doc se `scripts/check-rodin-doc-cells.py`, executado no CI
(job mini), validar as tres referencias abaixo contra a arvore real.
Referencia quebrada, flip de defconfig sem atualizar este doc ou
checker fora do CI reprovam o run.

- compatible: `xiaomi,rodin`
- defconfig: `CONFIG_ARCH_MEDIATEK=y`
- teste: `tests/test_check_rodin_dts_integrity.py`

Nota: Board rodin no DTS; boot offline provado por Image+DTB/QEMU, console no aparelho segue sem prova.
