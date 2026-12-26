# w5-73-cam5 — modos CSI-2/PHY/formatos da câmera 7.3

NAO-FLASHABLE, HW=0, offline. `modes.json` (âncoras de w1:
IMX882 0x10/CSI2 pai `null` B1, OV20B 0x10/CSI0, SC820CS 0x36/CSI4,
todos `disabled`; PHY/lanes/swap/polaridade/VC/data-type/formato/
Bayer/resolução/fps/blanking/link-freq/settle/deskew/embedded/
chip-ID `null` por sensor; receptor seninf ausente upstream B4)
+ `cam5_check.py` fail-closed (rc0 contrato consistente / rc2
REJECT) + `fixtures/fail_*.json`. Doc: `docs/swarm/w5-73-cam5.md`.
Testes: `python3 -B -m unittest tests.test_swarm_w5_73_cam5 -v`.
Nunca autoriza configurar PHY/declarar modo/energizar/carga/bind/
captura/flash/reboot/UFS/I2C; K05 não provado.
