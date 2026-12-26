# w1-73-mailbox — Mailbox/IPI: controlador/canal/cliente/shmem (NAO-FLASHABLE)

Linux 7.3, **HW=0, authorizes=false**. Owns só `lab/swarm/w1-73-mailbox/`,
este doc e `tests/test_swarm_w1_73_mailbox.py`. Sem push nesta lane.

## Ângulo

Antes de qualquer DTS/driver de mailbox (IPC com processadores remotos),
a camada que quebra em silêncio é a **consistência da topologia**: dois
clientes no mesmo canal (canal de mailbox é exclusivo), mensagem maior
que o slot do controlador, fila maior que o FIFO, cliente `rx` com
timeout/ack de transmissão, `tx_done=ack` sem `ack_required` (ou o
inverso), peer não declarado e — o mais fácil de perder em revisão —
clientes que cabem sozinhos na shmem mas **estouram o orçamento somados**.

## Regras (fail-closed)

- Envelope: `lane`/`kernel` exatos, `flashable=false`,
  `authorizes=false`, `hw_evidence=0` (inteiro, não `bool`), sem chave
  ausente nem desconhecida. `remotes`/`controllers`/`clients` não-vazios;
  nomes globalmente únicos entre remotos, controladores, shmem e clientes.
- Controladores: `reg` [base,size] alinhado a 4K, size>0, sem overlap
  entre regs e shmem; IRQ única e >0; `num_channels` em [1,64];
  `slot_size` potência de dois em [4,256]; `fifo_depth` potência de dois
  em [1,64].
- Shmem: base/size múltiplos de 4K, sem overlap com regs nem entre si.
- Clientes: controlador existente, canal inteiro em `[0,num_channels)`,
  par `(controlador,canal)` único (exclusivo), `peer` declarado em
  `remotes`, `direction` em {tx,rx,both}, `msg_size` múltiplo de 4 e
  ≤ `slot_size`, `queue_depth` potência de dois ≤ `fifo_depth`.
- Coerência tx: `rx` ⇒ `tx_done=none`, `timeout_ms=0`,
  `ack_required=false`; `tx`/`both` ⇒ `tx_done` em {ack,irq,poll},
  `timeout_ms` em [1,5000] e `ack_required` exatamente quando
  `tx_done=ack`.
- Shmem do cliente: `null` ou região declarada; `msg_size*queue_depth`
  cabe na região **e** a soma de todos os clientes da região também.
- Tipos estritos em tudo: `bool`≠`int`, `"false"`≠`false`, string
  numérica reprova. Documento vazio/não-objeto reprova.

## Limites honestos

Descritor e fixtures são **sintéticos**: nenhum nome de remoto, endereço,
IRQ, número de canais ou tamanho aqui é fato do MT6899/rodin. Antes de
usar em DTS real, extrair controladores/canais/IRQs/shmem do DTS/headers
vendor (fonte primária) e só então alimentar o checker. Checker verde ≠
hardware validado; continua NAO-FLASHABLE até prova em hardware com OK
explícito do Deivison.

## Verificação

30 fixtures (3 pass, 27 fail — exatamente uma violação por arquivo fail,
conferido em teste) + `tests/test_swarm_w1_73_mailbox.py` (fixtures,
mutações bool-int/string/vazio/estruturas e rc da CLI: pass=0, fail=1,
arquivo ausente≠0).
