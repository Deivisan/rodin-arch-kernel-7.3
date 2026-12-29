# gpu — rodin MT6899 (Linux 7.3)

Estado: **NAO-FLASHABLE, HW=0.** Este doc so conta como celula da
dimensao doc se `scripts/check-rodin-doc-cells.py`, executado no CI
(job mini), validar as tres referencias abaixo contra a arvore real.
Referencia quebrada, flip de defconfig sem atualizar este doc ou
checker fora do CI reprovam o run.

- compatible: `mediatek,mt6899-mali`
- defconfig: `CONFIG_DRM_PANTHOR=m`
- teste: `tests/test_check_rodin_gpu_mali_disabled.py`

Identidade NAO confirmada (G615 x G720, issue #17, HW=0, sem leitura
de GPU ID): so a familia Valhall CSF esta provada, entao o
driver e o Panthor (`mediatek,mt6899-mali` + `arm,mali-valhall-csf`),
nunca o Panfrost (JM, geracao errada; `# CONFIG_DRM_PANFROST is not
set`). `CONFIG_DRM_PANTHOR=m`, nunca `=y`, enquanto o no
`gpu@13000000` estiver `disabled` sem clocks/supply/power-domains/
OPP: clock/tensao/power do vendor vao via GPUEB/gpufreq, nao
portados. IOMMU: a Mali tem MMU propria (IRQ MMU) e o no vendor nao
declara `iommus`; `CONFIG_IOMMU_SUPPORT`/`CONFIG_MTK_IOMMU`
desligados e nenhum phandle SMI inventado. O checker acima pina
compatible/status/providers e esse defconfig, com teste negativo.
GPU nao provada nem offline como funcao; flip `okay` exige provider
GPUEB provado + HW + OK explicito.
