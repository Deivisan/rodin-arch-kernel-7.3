# w6-73-cam6 — buffers/DMA/IOMMU/fences da câmera 7.3

NAO-FLASHABLE, HW=0, offline. `buffers.json` (âncoras de w1:
IMX882 0x10/CSI2 pai `null` B1, OV20B 0x10/CSI0, SC820CS 0x36/CSI4,
todos `disabled`; num/tamanho/stride/alinhamento/heap dma-buf/
cache/IOMMU/endereço DMA/proteção/pool/metadados 3A/timestamp/
fence/chip-ID `null` por sensor; camsys/ISP/CCU ausentes upstream
B4/B3) + `cam6_check.py` fail-closed (rc0 contrato consistente /
rc2 REJECT) + `fixtures/fail_*.json`. Doc: `docs/swarm/w6-73-cam6.md`.
Testes: `python3 -B -m unittest tests.test_swarm_w6_73_cam6 -v`.
Nunca autoriza alocar/mapear/compartilhar buffer, energizar, carga,
bind, captura, flash, reboot, UFS ou I2C; K05 não provado.
