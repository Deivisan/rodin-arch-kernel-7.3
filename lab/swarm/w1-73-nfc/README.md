# w1-73-nfc — checker NFC/NCI (NAO-FLASHABLE)

Linux 7.3, **HW=0, authorizes=false, flashable=false**. Sem push nesta lane.

`check_nfc.py <descritor.json>` valida, fail-closed, a consistência
interna de um descritor NFC sintético: barramento I2C/SPI/UART e
endereço válido/único, IRQ única com trigger conhecido, GPIOs
enable/firmware/irq sem colisão de linha, supplies com janela de
tensão ordenada e sã, protocolos A/B/F/V e modos poll/listen/p2p/
card-emulation coerentes entre si, clock e frame máximo dentro dos
limites do descritor e rota de secure element (eSE/UICC) só para
protocolo ativo com card-emulation. Tipos são estritos: `bool` não
passa por `int`, `"false"` não passa por `false`, chave
ausente/desconhecida reprova.

Isto **não** afirma fatos do MT6899/rodin (chip NFC, endereços, GPIOs
e supplies reais exigem DTS/headers vendor como fonte primária antes
de qualquer número virar verdade) e não autoriza flash, reboot,
escrita em UFS nem merge.

Fixtures: 31 (3 `pass-*`, 28 `fail-*`, uma violação por arquivo).
Testes: `tests/test_swarm_w1_73_nfc.py`.
Doc: `docs/swarm/w1-73-nfc.md`.
