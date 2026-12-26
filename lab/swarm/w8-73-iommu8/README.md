# w8-73-iommu8 — ciclo de vida IOMMU (NAO-FLASHABLE)

Linux 7.3, **HW=0, authorizes=false, flashable=false, GIC sem ITS**.
Sem push/flash nesta lane.

`iommu8_checker.py <descritor.json>` valida, fail-closed, o ciclo de
vida de um descritor IOMMU sintético: regime de tradução (stage=1,
ASID único em [1,255], granule em {4K,16K,64K}, `page_sizes` múltiplos
do granule incluindo o granule, `iova_bits` em [32,48]), isolamento
(device em um único grupo, um grupo por domínio, domínio/grupo sem
claim morto) e a sequência de operações
`attach -> map -> sync -> unmap -> invalidate -> detach` (map só com
attach, sem overlap vivo, sem remap de IOVA antes do invalidate da
TLB, unmap/sync/invalidate exatos, detach sem mapping vivo nem
invalidate pendente, fecho sem vazamento). DMA executável (`prot` com
`x`) e MSI via IOMMU/ITS reprovam. Tipos estritos: `bool` não passa
por `int`, `"false"` não passa por `false`, chave ausente/desconhecida
reprova.

Isto **não** afirma fatos do MT6899/rodin (ASIDs, granules e limites
reais exigem DTS/headers vendor como fonte primária) e não autoriza
flash, reboot, escrita em UFS nem merge.

Fixtures: 27 (3 `pass-*`, 24 `fail-*`).
Testes: `tests/test_swarm_w8_73_iommu8.py`.
