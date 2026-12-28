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
No `mediatek,mt6899-suspend` disabled em mt6899.dtsi, casado com
o binding `power/mediatek,mt6899-suspend.yaml` (status const
disabled) e com o esqueleto fail-closed
`drivers/misc/mediatek/suspend/mt6899-suspend-rodin.c` (probe
-EOPNOTSUPP, objeto compile-only no mini-build, fora da Image).
Compilar e descrever nao habilitam suspend: SPM/SCP/wakeup sem
medicao, CONFIG_SUSPEND/CPU_IDLE off, HW=0, NAO-FLASHABLE.
