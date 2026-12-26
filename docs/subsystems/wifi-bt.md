# wifi-bt — rodin MT6899 (Linux 7.3)

Estado: **NAO-FLASHABLE, HW=0.** Este doc so conta como celula da
dimensao doc se `scripts/check-rodin-doc-cells.py`, executado no CI
(job mini), validar as tres referencias abaixo contra a arvore real.
Referencia quebrada, flip de defconfig sem atualizar este doc ou
checker fora do CI reprovam o run.

- compatible: `mediatek,wifi`
- defconfig: `# CONFIG_CFG80211 is not set`
- teste: `tests/test_73_real_wireless_ext.py`

Nota: Wi-Fi/BT do combo connsys sem cfg80211 armado; firmware nao carregado.
