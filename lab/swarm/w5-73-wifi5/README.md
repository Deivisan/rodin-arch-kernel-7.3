# w5-73-wifi5 — datapath/QoS/offload Wi-Fi p/ kernel 7.3 (rodin)

**NAO-FLASHABLE, HW0/offline.** Owns: `lab/swarm/w5-73-wifi5/**`,
`docs/swarm/w5-73-wifi5.md`, `tests/test_swarm_w5_73_wifi5.py`.

Eixo pós-w1 (etapas 0–7), pós-w2 (fecho gen4m/core/firmware/regdb),
pós-w3 (runtime/coexistência/power/recovery) e pós-w4
(segurança/mobilidade): contrato de datapath desenhado — filas
WMM/QoS e mapeamento DSCP/TID, offload e agregação
A-MPDU/A-MSDU/block-ack, controle de fluxo/fila (AQL, backpressure,
drop, multicast, MTU) e métricas agregadas com redação. Nenhum
tráfego ou medição foi executado; offload/agregação nascem
`unknown`, TSO é `forbidden-design` e nenhum número de throughput/
latência entra no manifesto.

- `manifest.json` — desenho honesto: só G0 passa (pré-requisito w4
  `blocked-security`, QoS/offload/fila/métricas unknown);
  `hw_percent=0`, `authorizes=false`.
- `matriz.json` — gates G0–G5, categorias, features, contadores,
  invariantes.
- `wifi5_checker.py` — checker fail-closed (stdlib).
- `wifi5_gen_fixtures.py` — gera manifest/matriz/fixtures
  deterministicamente.
- `fixtures/` — geradas pelo script (2 PASS, resto FAIL, um por regra).

```sh
python3 lab/swarm/w5-73-wifi5/wifi5_checker.py
python3 lab/swarm/w5-73-wifi5/wifi5_checker.py --fixtures
python3 -m unittest tests.test_swarm_w5_73_wifi5
```
