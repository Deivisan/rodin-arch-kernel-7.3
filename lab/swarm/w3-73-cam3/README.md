# w3-73-cam3 — alimentação da câmera 7.3 (foco B6/WL2866D)

NAO-FLASHABLE, HW=0, offline. `power.json` (trilhos por sensor de
w1; tensão/corrente/regulador/ordem/tempos `null`; WL2866D
compartilhado wide/front sem trilho atribuído e relação do
ultrawide `null`; 0 sensores energizados autorizados agora) +
`cam3_check.py` fail-closed (rc0 contrato consistente / rc2
REJECT) + `fixtures/fail_*.json`. Doc: `docs/swarm/w3-73-cam3.md`.
Testes: `python3 -B -m unittest tests.test_swarm_w3_73_cam3 -v`.
Nunca autoriza energizar/carga/bind/captura/flash/reboot/UFS;
K05 não provado.
