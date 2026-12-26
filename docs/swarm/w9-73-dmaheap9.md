# w9-73-dmaheap9 — dma-buf heaps system/CMA: alocação/fence (NAO-FLASHABLE)

Linux 7.3, rodin/MT6899, **HW=0, authorizes=false, flashable=false,
IOMMU/GIC sem ITS**. Owns só `lab/swarm/w9-73-dmaheap9/`, este doc e
`tests/test_swarm_w9_73_dmaheap9.py`. Sem push/flash nesta lane.

## Eixo novo

Não havia `docs/swarm/*dma*`, `*ion*` nem `*heap*` no repo 7.3 (lanes
dma anteriores são APDMA/UART; iommu cobre topologia e ciclo de
domínio/grupo). Nenhuma julga o **contrato de alocação compartilhada**
entre câmera/display/GPU via dma-buf heaps: qual heap cada consumidor
pode usar, contiguidade física, tamanho de pool e a fence que separa
produtor de consumidor. É onde moram: câmera pedindo contíguo em heap
system, pool CMA com tamanho inventado sem fonte no DTS, ION legado
ressuscitado, display lendo frame antes do signal, free com produtor
ainda escrevendo e buffer vazado no teardown.

## Regras (fail-closed)

- Envelope: `lane`/`kernel` exatos, `flashable=false`,
  `authorizes=false`, `hw_evidence=0` (inteiro, não `bool`),
  `its_present=false`, `msi_via_iommu=false`; sem chave ausente nem
  desconhecida em nenhum nível.
- Heaps: exatamente os kinds `system` e `cma` presentes (`ion`
  proibido — legado removido); nome único. CMA é `contiguous=true`,
  system não promete contiguidade. **Tamanho sem fonte é invenção:**
  `source=null` ⇒ `size_bytes=null`; com fonte, tamanho inteiro >0
  alinhado a 4096 e o checker limita a soma das alocações vivas ao
  pool. System heap não tem pool fixo (`size_bytes=null` sempre).
- Consumidores: exatamente `camera`, `display`, `gpu`, cada um preso
  a um heap existente; `needs_contiguous=true` exige heap CMA.
- Operações como máquina de estados por buffer: `alloc` (id nunca
  reutilizado, só no heap contratado do consumidor, tamanho >0
  alinhado a `alignment` potência de 2 em [4096, 2MiB]) →
  `share` (só p/ outro consumidor, sem duplicar, antes do signal) →
  `sync` (direção válida, antes do signal; obrigatório antes do
  signal se o heap é cacheável) → `signal` (só o produtor/dono, uma
  vez) → `wait` (só dono ou quem recebeu share, depois do signal) →
  `free` (só depois do signal e, havendo share, depois de wait).
  Fecho limpo: nenhum buffer/fence vivo ao fim.
- Tipos estritos: `bool`≠`int`, `"false"`≠`false`, negativo reprova,
  documento vazio/não-objeto reprova.

## Limites honestos

Descritor e fixtures são **sintéticos**: nenhum tamanho de pool CMA,
alinhamento ou necessidade de contiguidade aqui é fato do MT6899/rodin
— por isso os tamanhos nascem `null` até haver fonte primária
(DTS/headers vendor: `reserved-memory`/CMA, heaps expostos em
`/dev/dma_heap/`). Checker verde ≠ hardware validado; continua
NAO-FLASHABLE até prova em hardware com OK explícito do Deivison.

## Verificação

33 fixtures (3 pass, 30 fail) + `tests/test_swarm_w9_73_dmaheap9.py`
(14 testes: fixtures, mutações bool-int/string/vazio/negativo,
tamanho-sem-fonte, ION, contiguidade, fence, vazamento e rc da CLI:
pass=0, fail=1, sem arg/ausente ≠0).

Signed-off-by: Deivinho (Muse) <deivinho@muse.ai>
