# ufs — rodin MT6899 (Linux 7.3)

Estado: **NAO-FLASHABLE, HW=0.** Este doc so conta como celula da
dimensao doc se `scripts/check-rodin-doc-cells.py`, executado no CI
(job mini), validar as tres referencias abaixo contra a arvore real.
Referencia quebrada, flip de defconfig sem atualizar este doc ou
checker fora do CI reprovam o run.

- compatible: `mediatek,mt6899-ufshci`
- defconfig: `# CONFIG_SCSI_UFS_MEDIATEK is not set`
- teste: `tests/test_rodin_storage_guard.py`

Nota: UFS MediaTek desarmado; escrita em UFS/GPT proibida sem OK nomeado.
Binding disabled-only em `Documentation/devicetree/bindings/{ufs,phy,clock}/`
(`mediatek,mt6899-ufs.yaml`, `mediatek,mt6899-ufsphy.yaml`,
`mediatek,mt6899-ufscfg.yaml`), gate `scripts/check-rodin-ufs-binding.py`
+ `tests/test_rodin_ufs_binding.py` no CI (guardas/testes/dt-binding).
