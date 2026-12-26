# w1-73-i2c — checker I2C (NAO-FLASHABLE)

Linux 7.3, **HW=0, authorizes=false, flashable=false**. Sem push nesta lane.

`check_i2c.py <descritor.json>` valida, fail-closed, a consistência interna
de barramentos I2C sintéticos estilo MTK: id/nome únicos, `reg` alinhado a
4K sem overlap, IRQ única, `clock_hz` múltiplo inteiro ≥2× de `speed_hz`
(velocidades padrão 100k/400k/1M/3.4M), timing SCL (`scl_high_ns`/
`scl_low_ns` acima dos mínimos da velocidade e somando período compatível
com ela), endereçamento 7-bit (0x08–0x77, faixas reservadas reprovam) ou
10-bit (0x000–0x3ff), endereço único **por barramento** (o mesmo endereço
em barramentos diferentes passa), `compatible` no formato `vendor,part`,
pull-up em [500,100000] Ω e canais DMA únicos entre todos os barramentos.
Tipos são estritos: `bool` não passa por `int`, `"false"` não passa por
`false`, chave ausente/desconhecida reprova.

Isto **não** afirma fatos do MT6899/rodin (ids, endereços, IRQs, clocks e
dispositivos reais exigem DTS/headers vendor como fonte primária antes de
qualquer número virar verdade) e não autoriza flash, reboot, escrita em
UFS nem merge.

Fixtures: 27 (4 `pass-*`, 23 `fail-*`, uma violação por arquivo).
Testes: `tests/test_swarm_w1_73_i2c.py`.
