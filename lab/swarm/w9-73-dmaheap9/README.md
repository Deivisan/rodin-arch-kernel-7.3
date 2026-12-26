# w9-73-dmaheap9

Contrato dma-buf heaps system/CMA p/ camera/display/GPU (alocacao+fence).
NAO-FLASHABLE, HW=0, authorizes=false, IOMMU sem ITS. Tamanhos de pool
null sem fonte. Uso: `python3 dmaheap9_checker.py fixtures/pass-minimo-tamanhos-null.json`
(rc 0 pass, 1 fail, 2 uso). Fixtures sinteticas, nao sao fato do MT6899.
