# w10-73-dmaengine10 — APDMA canais/cyclic: desenho dmaengine (NAO-FLASHABLE)

Linux 7.3, rodin/MT6899, **HW=0, authorizes=false, flashable=false,
IOMMU/GIC sem ITS**. Owns só `lab/swarm/w10-73-dmaengine10/`, este doc
e `tests/test_swarm_w10_73_dmaengine10.py`. Sem push/flash nesta lane.

## Eixo novo (vs dmaheap9)

Lido `docs/swarm/w9-73-dmaheap9.md` antes: lá é o contrato de
**alocação dma-buf heap** system/CMA + fence entre câmera/display/GPU.
Nada disso julga o **dmaengine do APDMA**: qual canal cada cliente
(uart/audio/spi) detém com exclusividade, e o ciclo de vida do
descritor — cyclic para áudio (períodos, callback por período com
wrap, pause/resume, terminate) vs slave para uart/spi (complete).
É onde moram: dois clientes no mesmo canal, buffer cyclic que não é
`periods*period_bytes`, callback pulando período após resume, cyclic
"completando" sozinho e liberando canal com o HW ainda rodando,
segundo descritor num canal ocupado e número de canais/FIFO/burst
inventado sem fonte no DTS.

## Regras (fail-closed)

- Envelope: `lane`/`kernel` exatos, `flashable=false`,
  `authorizes=false`, `hw_evidence=0` (inteiro, não `bool`),
  `its_present=false`, `msi_via_iommu=false`; sem chave ausente nem
  desconhecida em nenhum nível.
- **Valores null:** `channel_count`/`fifo_bytes`/`max_burst` do
  controlador e `index` de canal só existem com `source`; sem fonte
  ⇒ `null` obrigatório. Com fonte: inteiros >0, `max_burst` potência
  de 2, `index` único e `< channel_count`, canais desenhados
  `<= channel_count`. Burst de descritor slave: `null` enquanto
  `max_burst` for null; com fonte, potência de 2 `<= max_burst` e
  `len_bytes` múltiplo dele.
- Clientes exatamente `uart`, `audio`, `spi`, um canal exclusivo por
  cliente (sem compartilhamento); áudio é o cliente cyclic
  (`needs_cyclic=true`, exige `cyclic_supported=true`), uart/spi são
  slave. Direção do descritor = direção contratada do cliente.
- Operações como máquina de estados por descritor (id nunca
  reutilizado, **um descritor vivo por canal**): `prep_cyclic`
  (`periods>=2`, `buffer_bytes == periods*period_bytes`) ou
  `prep_slave` → `submit` → `issue` → cyclic: `callback` na ordem
  `0..periods-1` com wrap, `residue` em `[0,buffer)`, `pause`/`resume`
  sem pular período, `terminate` obrigatório antes de `release`,
  `complete` proibido (cyclic nunca termina sozinho); slave:
  `complete` antes de `release`, `terminate`/`callback` proibidos.
  Fecho limpo: nenhum descritor vivo ao fim.
- Tipos estritos: `bool`≠`int`, `"false"`≠`false`, negativo reprova,
  documento vazio/não-objeto reprova.

## Limites honestos

Descritor e fixtures são **sintéticos**: nenhum número de canais,
índice, FIFO, burst, períodos ou tamanhos aqui é fato do MT6899/rodin
— por isso os valores de HW nascem `null` até haver fonte primária
(DTS/headers vendor do APDMA: `dmas`/`dma-names` dos clientes,
`#dma-cells`, binding `mediatek,mtk-uart`/APDMA). Checker verde ≠
hardware validado; continua NAO-FLASHABLE até prova em hardware com
OK explícito do Deivison.

## Verificação

35 fixtures (3 pass, 32 fail) + `tests/test_swarm_w10_73_dmaengine10.py`
(18 testes: fixtures, mutações bool-int/string/vazio/negativo, valores
null sem fonte, canal exclusivo, cyclic vs slave, callback/wrap,
pause/resume, terminate vs complete, canal ocupado, burst e rc da
CLI: pass=0, fail=1, sem arg/ausente ≠0).

Signed-off-by: Deivinho (Muse) <deivinho@muse.ai>
