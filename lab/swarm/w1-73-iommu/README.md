# w1-73-iommu — checker IOMMU/SMI (NAO-FLASHABLE)

Linux 7.3, **HW=0, authorizes=false, flashable=false**. Sem push nesta lane.

`check_iommu_smi.py <descritor.json>` valida, fail-closed, a consistência
interna de uma topologia IOMMU/SMI sintética: SMI commons e LARBs (id, nome,
`reg` alinhado/sem overlap, portas únicas, IRQ de fault única), consumidores
com specifier tipo `iommus` apontando para LARB/porta existentes e sem
duplicar `(larb,porta)`, modo somente `translated` (bypass/identity
proibidos), janela IOVA alinhada, potência de dois, dentro de
`address_bits` e fora das regiões reservadas. Tipos são estritos: `bool`
não passa por `int`, `"false"` não passa por `false`, chave
ausente/desconhecida reprova.

Isto **não** afirma fatos do MT6899/rodin (ids, endereços e limites reais
exigem DTS/headers vendor como fonte primária antes de qualquer número
virar verdade) e não autoriza flash, reboot, escrita em UFS nem merge.

Fixtures: 23 (3 `pass-*`, 20 `fail-*`, uma violação por arquivo).
Testes: `tests/test_swarm_w1_73_iommu.py`.
