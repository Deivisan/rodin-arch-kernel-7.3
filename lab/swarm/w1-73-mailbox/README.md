# w1-73-mailbox — checker mailbox/IPI (NAO-FLASHABLE)

Linux 7.3, **HW=0, authorizes=false, flashable=false**. Sem push nesta lane.

`check_mailbox.py <descritor.json>` valida, fail-closed, a consistência
interna de uma topologia mailbox sintética: controladores (`reg` alinhado
sem overlap com shmem, IRQ única, canais/slot/FIFO em potência de dois),
remotos declarados e clientes com canal exclusivo `(controlador,canal)`,
peer declarado, `msg_size` múltiplo de 4 dentro do slot, `queue_depth`
dentro do FIFO, coerência direção × `tx_done`/`timeout_ms`/`ack_required`
(rx sem tx; ack só com `tx_done=ack`) e orçamento de shmem por cliente e
agregado. Tipos são estritos: `bool` não passa por `int`, `"false"` não
passa por `false`, chave ausente/desconhecida reprova.

Isto **não** afirma fatos do MT6899/rodin (controladores, canais, IRQs e
shmem reais exigem DTS/headers vendor como fonte primária antes de
qualquer número virar verdade) e não autoriza flash, reboot, escrita em
UFS nem merge.

Fixtures: 30 (3 `pass-*`, 27 `fail-*`, uma violação por arquivo fail).
Testes: `tests/test_swarm_w1_73_mailbox.py`.
