# w4-73-cam4 — sinais de controle da câmera 7.3

NAO-FLASHABLE, HW=0, offline. `signals.json` (âncoras de w1:
IMX882 0x10/CSI2 pai `null` B1, OV20B 0x10/CSI0, SC820CS 0x36/CSI4,
todos `disabled`; MCLK/reset/pwdn/GPIO/polaridade/delay/pinctrl/
clocks/interrupção/EEPROM/flash/chip-ID `null` por sensor) +
`cam4_check.py` fail-closed (rc0 contrato consistente / rc2 REJECT)
+ `fixtures/fail_*.json`. Doc: `docs/swarm/w4-73-cam4.md`.
Testes: `python3 -B -m unittest tests.test_swarm_w4_73_cam4 -v`.
Nunca autoriza GPIO/MCLK/energizar/carga/bind/captura/flash/reboot/
UFS; K05 não provado.
