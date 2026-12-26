# modem-ccci — rodin MT6899 (Linux 7.3)

Estado: **NAO-FLASHABLE, HW=0.** Este doc so conta como celula da
dimensao doc se `scripts/check-rodin-doc-cells.py`, executado no CI
(job mini), validar as tres referencias abaixo contra a arvore real.
Referencia quebrada, flip de defconfig sem atualizar este doc ou
checker fora do CI reprovam o run.

- compatible: `mediatek,ccci_ccif`
- defconfig: `# CONFIG_WWAN is not set`
- teste: `tests/test_73_real_modem_ext_1918.py`

Nota: CCCI disabled e stack WWAN estrangeira desarmada; modem nao prova nada offline.
