# suspend — rodin MT6899 (Linux 7.3)

Estado: **NAO-FLASHABLE, HW=0.** Este doc so conta como celula da
dimensao doc se `scripts/check-rodin-doc-cells.py`, executado no CI
(job mini), validar as tres referencias abaixo contra a arvore real.
Referencia quebrada, flip de defconfig sem atualizar este doc ou
checker fora do CI reprovam o run.

- compatible: `arm,psci-1.0`
- defconfig: `# CONFIG_SUSPEND is not set`
- teste: `tests/test_rodin_watchdog_rtc_suspend.py`

Nota: PSCI descrito, suspend desarmado no defconfig; resume nao provado.
