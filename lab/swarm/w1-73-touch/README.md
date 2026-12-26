# w1-73-touch — touch Goodix SPI 7.3 (desenho offline, NAO-FLASHABLE)

HW0. Zero flash/reboot/UFS/escrita SPI real/raw forçado. Sem push nesta lane.

- `matriz.json`: 12 itens (controlador, SPI, IRQ/GPIO9, reset, power,
  fw/config, DT/compatible, pinctrl, input, suspend, storm-guard, modelo)
  × gate × evidência; `acoes_permitidas=[]` em todos.
- Quarentena: `dt-binding-compatible` e `modelo-chip` — modelo exato e
  compatible não constam das fontes lidas; proibido chutar.
- Evidência herdada (6.6, w45-66-touch17): IRQ ~135/s + header SPI zero +
  GPIO9 low não separa raw forçado de fw/config ausente.
- `check_touch.py`: fail-closed, teto
  `DESENHO_COMPLETO_PEDIR_REVISAO_EXECUCAO_PROIBIDA`.
- `fixtures/`: 1 pass + 18 fails de 1 defeito. Rodar `./run.sh`.
