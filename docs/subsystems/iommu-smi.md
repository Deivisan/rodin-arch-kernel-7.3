# iommu-smi — rodin MT6899 (Linux 7.3)

Estado: **NAO-FLASHABLE, HW=0.** Este doc so conta como celula da
dimensao doc se `scripts/check-rodin-doc-cells.py`, executado no CI
(job mini), validar as tres referencias abaixo contra a arvore real.
Referencia quebrada, flip de defconfig sem atualizar este doc ou
checker fora do CI reprovam o run.

- compatible: `mediatek,mt6899-smi-common`
- defconfig: `# CONFIG_MTK_IOMMU is not set`
- teste: `tests/test_73_real_iommu_smi.py`

Nota: SMI/IOMMU fail-closed: sem provider provado, nenhum consumidor DMA deve armar.
