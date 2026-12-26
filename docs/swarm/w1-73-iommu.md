# w1-73-iommu — IOMMU/SMI: topologia LARB/porta/consumidor (NAO-FLASHABLE)

Linux 7.3, **HW=0, authorizes=false**. Owns só `lab/swarm/w1-73-iommu/`,
este doc e `tests/test_swarm_w1_73_iommu.py`. Sem push nesta lane.

## Ângulo

Lanes IOMMU anteriores cobriram banks/gates, fault recovery e transição
temporal. Esta cobre a camada que falta antes de qualquer DTS: a
**consistência da topologia** — SMI common, LARBs e suas portas, o
specifier `iommus` de cada consumidor e a janela IOVA. Um erro aqui
(porta inexistente, specifier duplicado, consumidor em bypass, IOVA sobre
região reservada) é silencioso em revisão visual e fatal em bring-up.

## Regras (fail-closed)

- Envelope: `lane`/`kernel` exatos, `flashable=false`,
  `authorizes=false`, `hw_evidence=0` (inteiro, não `bool`), sem chave
  ausente nem desconhecida, `address_bits` em [32,48].
- SMI commons + LARBs: nomes globalmente únicos, id de LARB único,
  `reg` [base,size] alinhado a 4K, size>0, sem overlap entre todos,
  portas não-vazias/únicas/≥0, IRQ de fault única e >0. `larbs` vazio
  reprova.
- Consumidores: `iommus` não-vazio, cada specifier `{larb,port}` inteiro
  referenciando LARB e porta existentes, par `(larb,porta)` único entre
  todos os consumidores, `mode` somente `translated`.
- IOVA: base alinhada a 4K, size potência de dois, fim dentro de
  `2^address_bits`, sem sobrepor região reservada (reservadas também sem
  overlap entre si).
- Tipos estritos em tudo: `bool`≠`int`, `"false"`≠`false`, string
  numérica reprova. Documento vazio/não-objeto reprova.

## Limites honestos

Descritor e fixtures são **sintéticos**: nenhum id, endereço, IRQ ou
limite aqui é fato do MT6899/rodin. Antes de usar em DTS real, extrair
LARBs/portas/IRQs do DTS/headers vendor (fonte primária) e só então
alimentar o checker. Checker verde ≠ hardware validado; continua
NAO-FLASHABLE até prova em hardware com OK explícito do Deivison.

## Verificação

23 fixtures (3 pass, 20 fail — uma violação por arquivo) +
`tests/test_swarm_w1_73_iommu.py` (fixtures, mutações bool-int/string/
vazio e rc da CLI: pass=0, fail=1, arquivo ausente≠0).
