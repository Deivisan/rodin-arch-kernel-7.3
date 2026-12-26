# w8-73-iommu8 — IOMMU: ciclo de vida domínio/grupo (NAO-FLASHABLE)

Linux 7.3, rodin/MT6899, **HW=0, authorizes=false, flashable=false,
GIC sem ITS**. Owns só `lab/swarm/w8-73-iommu8/`, este doc e
`tests/test_swarm_w8_73_iommu8.py`. Sem push/flash nesta lane.

## Eixo novo

As lanes IOMMU anteriores cobriram a topologia estática
(LARB/porta/consumidor/`iommus`, w1-73-iommu), fault/IOVA por
consumidor, a consistência banks/gates e a transição temporal
G2->G3->G4. Nenhuma julga o **ciclo de vida** em runtime: a ordem
`attach -> map -> sync -> unmap -> invalidate(TLB) -> detach`, o
regime de tradução do domínio e o isolamento entre grupos. É onde
moram os bugs silenciosos clássicos: mapear antes do attach, remapear
um IOVA cuja entrada de TLB velha ainda vive, desanexar com mapping
vivo, vazar attach/mapping no teardown, dois grupos dividindo domínio
(blast radius cruzado) e device em dois grupos.

## Regras (fail-closed)

- Envelope: `lane`/`kernel` exatos, `flashable=false`,
  `authorizes=false`, `hw_evidence=0` (inteiro, não `bool`), sem chave
  ausente nem desconhecida em nenhum nível.
- GIC sem ITS: `its_present=false` e `msi_via_iommu=false` obrigatórios;
  reivindicar tradução de MSI via IOMMU/ITS reprova.
- Domínios: nome único, ASID único em [1,255] (0 reservado), `stage=1`
  (stage2 exigiria hipervisor), granule em {4K,16K,64K},
  `page_sizes` crescente/único, múltiplos do granule e contendo o
  granule, `iova_bits` em [32,48]. Domínio sem grupo reprova.
- Grupos: id único, domínio existente e **exclusivo** (um grupo por
  domínio), `devices` não-vazio, device em um único grupo no total.
- Operações, em ordem, como máquina de estados: `attach` único por
  vez; `map` só com o grupo do domínio anexado, `va`/`size` alinhados
  ao granule, dentro de `2^iova_bits`, sem overlap com mapping vivo
  nem com IOVA aguardando invalidate, `prot` em {r,w,rw} (DMA
  executável proibido); `sync` só sobre mapping vivo exato, direção em
  {to_device,from_device,bidirectional}; `unmap` só exato e gera
  invalidate pendente; `invalidate` só quita pendente exato (espúrio ou
  sobre mapping vivo reprova); `detach` só sem mapping vivo e sem
  invalidate pendente. Fecho limpo: nenhum grupo anexado, mapping vivo
  ou invalidate pendente ao fim, e todo grupo anexado ao menos uma vez.
- Tipos estritos em tudo: `bool`≠`int`, `"false"`≠`false`, string
  numérica reprova. Documento vazio/não-objeto reprova.

## Limites honestos

Descritor e fixtures são **sintéticos**: nenhum ASID, granule, page
size, endereço ou limite aqui é fato do MT6899/rodin. Antes de usar
com consumidores reais, extrair o regime de tradução do DTS/headers
vendor (fonte primária) e só então alimentar o checker. Checker verde
≠ hardware validado; continua NAO-FLASHABLE até prova em hardware com
OK explícito do Deivison.

## Verificação

27 fixtures (3 pass, 24 fail) + `tests/test_swarm_w8_73_iommu8.py`
(fixtures, mutações bool-int/string/vazio, isolamento, vazamentos e rc
da CLI: pass=0, fail=1, arquivo ausente/sem arg ≠0).
