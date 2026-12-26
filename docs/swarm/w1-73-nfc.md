# w1-73-nfc — NFC/NCI: descritor de controlador (NAO-FLASHABLE)

Linux 7.3, **HW=0, authorizes=false**. Owns só `lab/swarm/w1-73-nfc/`,
este doc e `tests/test_swarm_w1_73_nfc.py`. Sem push nesta lane.

## Ângulo

Antes de qualquer DTS/driver NFC, a camada que reprova em silêncio é a
**consistência do descritor do controlador**: endereço I2C reservado,
GPIO enable/firmware/irq colidindo, supply com janela invertida, rota
de secure element para protocolo que o controlador nem anuncia, ou
card-emulation sem listen. Esta lane trava essas regras num checker
fail-closed sobre descritor JSON sintético, no padrão das lanes irmãs.

## Regras (fail-closed)

- Envelope: `lane`/`kernel` exatos, `flashable=false`,
  `authorizes=false`, `hw_evidence=0` (inteiro, não `bool`), sem chave
  ausente nem desconhecida, `controllers` não-vazio.
- Barramento: `i2c` com endereço 7-bit fora das faixas reservadas
  (0x08–0x77), `spi` com chip-select 0–7, `uart` com `address=0`;
  tupla `(tipo,id,endereço)` única entre controladores, nome único.
- IRQ: número >0 único entre controladores, trigger em
  {rising, falling, level-high, level-low}.
- GPIOs: exatamente `enable`/`firmware`/`irq`, cada um
  `{chip,line,active_low}` com `active_low` bool estrito e
  `(chip,line)` globalmente único (nenhum papel divide linha).
- Supplies: lista não-vazia, nome único por controlador,
  `1.0V <= min_uv <= max_uv <= 5.5V` em microvolts inteiros.
- Protocolos ⊆ {nfc-a, nfc-b, nfc-f, nfc-v}, sem duplicar; modos
  ⊆ {poll, listen, p2p, card-emulation}, sempre com `poll`,
  `card-emulation` exige `listen`, `p2p` exige `poll+listen`.
- Clock `xtal`/`pll` com frequência no conjunto aceito do descritor,
  `max_frame_bytes` inteiro em [32,4096], `wakeup` bool estrito.
- Secure element: `none` ⇒ `routes=[]`; `ese`/`uicc` ⇒ rotas
  não-vazias, só para protocolos ativos, e exige `card-emulation`.
- Tipos estritos em tudo: `bool`≠`int`, `"false"`≠`false`, string
  numérica reprova. Documento vazio/não-objeto reprova.

## Limites honestos

Descritor e fixtures são **sintéticos**: nenhum chip, endereço, GPIO,
IRQ, supply ou frequência aqui é fato do MT6899/rodin — nem se afirma
qual controlador NFC o aparelho tem. Antes de usar em DTS real,
extrair barramento/endereço/GPIOs/supplies do DTS/headers vendor
(fonte primária) e só então alimentar o checker. Checker verde ≠
hardware validado; continua NAO-FLASHABLE até prova em hardware com
OK explícito do Deivison. Zero flash/reboot/UFS/GPT nesta lane.

## Verificação

31 fixtures (3 pass, 28 fail — uma violação por arquivo) +
`tests/test_swarm_w1_73_nfc.py` (fixtures, mutações bool-int/string/
vazio/estrutura e rc da CLI: pass=0, fail=1, sem-arg=2, ausente≠0).
