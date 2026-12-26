# w1-73-cam — contrato do grafo pipeline 7.3

NAO-FLASHABLE, HW=0, offline. `pipeline.json` (sensores disabled,
CSI esperadas, seninf/camsys/CCU ausentes upstream, 8 arestas não
verificadas, B1–B6 abertos) + `cam_check.py` fail-closed (rc0
contrato consistente / rc2 REJECT) + `fixtures/fail_*.json`.
Doc: `docs/swarm/w1-73-cam.md`. Testes:
`python3 -B -m unittest tests.test_swarm_w1_73_cam -v`.
Nunca autoriza carga/bind/captura/flash/reboot/UFS; K05 não provado.
