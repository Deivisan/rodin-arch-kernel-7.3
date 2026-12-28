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

## Mapa de consumidores (issue #24, gate G2 — offline, HW=0)

Provider descrito nao e consumidor armado: os 42 nos de
`mt6899-iommu-smi.dtsi` (3 SMI common, 35 larb, disp/mdp/apu0/apu1
IOMMU) estao `disabled`, com `#iommu-cells = <1>` nos 4 IOMMU e
`#mediatek,larb-cells = <1>` nos 35 larb, e **zero** phandle de
consumidor (`iommus =`, `mediatek,larb =`, `mediatek,smi-supply =`)
no DTS. Stream/port IDs de consumidor nao estao descritos nem
provados: inventar um ligaria DMA a traducao nao validada.

| Consumidor | Provider futuro | Hoje | O que muda quando o provider existir de verdade |
|---|---|---|---|
| display (#21) | disp-iommu + larb do pipeline | sem `iommus`, disabled/gate | ganha `iommus = <&disp_iommu ID>` + `mediatek,larb` so com ID medido, clocks/power provados e flip revisado |
| camera (#14) | mdp-iommu / larbs de imagem | sem `iommus`, disabled/gate | idem; sem ID provado continua sem DMA traduzido |
| GPU (#17) | IOMMU/larb do bloco grafico | sem `iommus`, `gpu:driver` segue "nao" | provider existir nao credita GPU: driver dela e celula separada |
| APU | apu-iommu0/apu-iommu1 | sem `iommus`, disabled | idem, atras do gate do bloco APU |
| USB/UFS/video (#20 e DMA em geral) | a mapear contra evidencia read-only (G2) | sem `iommus` descrito | so entra no mapa com stream ID confrontado; ate la, pendente de hardware |

Coerencia dos tres lados (binding == DTS == of_match, probe
`-ENODEV`, simbolos off) e provada offline por
`scripts/check-rodin-iommu-smi-coerencia.py` +
`tests/test_73_real_iommu_smi_coerencia.py` (mutantes por lado).
Nada aqui promete funcionamento em hardware nem autoriza
`status = "okay"`: flip de placar exige reauditoria independente.
