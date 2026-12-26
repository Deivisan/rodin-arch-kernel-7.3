# w8-73-connsys8

NAO-FLASHABLE, HW=0, authorizes=false. Checker fail-closed de plano
declarativo CONSYS: grafo WMT→STP→Wi-Fi/BT/GPS/FM, canal logico unico
por funcao, coexistencia Wi-Fi+BT declarada. NVRAM sagrada: nenhuma
identidade/calibracao entra no plano. Detalhe em
`docs/swarm/w8-73-connsys8.md`.

Uso: `python3 connsys8_checker.py PLANO.json` (0=PASS, 1=FAIL, 2=ilegivel).
