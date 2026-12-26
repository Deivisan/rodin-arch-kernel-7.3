# opp-cpufreq — rodin MT6899 (Linux 7.3)

Estado: **NAO-FLASHABLE, HW=0.** Este doc so conta como celula da
dimensao doc se `scripts/check-rodin-doc-cells.py`, executado no CI
(job mini), validar as tres referencias abaixo contra a arvore real.
Referencia quebrada, flip de defconfig sem atualizar este doc ou
checker fora do CI reprovam o run.

- compatible: `mediatek,mt6899-cpufreq-hw`
- defconfig: `CONFIG_ARM_MEDIATEK_CPUFREQ_HW=m`
- teste: `tests/test_cpufreq_hw_mt6899.py`

Nota: Cpufreq-hw modular; frequencias reais no aparelho nao medidas.
