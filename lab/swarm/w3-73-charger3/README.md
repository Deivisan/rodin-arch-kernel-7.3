# w3-73-charger3 — transicoes de carga 7.3 (offline, NAO-FLASHABLE)

NO_GO_LOAD, prova_hw=0, carga/pd-request/pps/ilim-write/ichg-write/
jeita-bypass/fault-clear/offmode proibidos nesta lane. Docs:
matriz.json (16 transicoes de->para com precondicao/criterio/gate/
evidencia/lacuna, 6 criticas em quarentena, recovery sem atalho
fault_latch->carga). Checker fail-closed + 1 pass/34 fixtures fail.
Ver docs/swarm/w3-73-charger3.md.

```bash
python3 -B lab/swarm/w3-73-charger3/check_charger3.py lab/swarm/w3-73-charger3/fixtures/pass-transicoes-offline.json
python3 -B -m unittest tests/test_swarm_w3_73_charger3.py -v
bash lab/swarm/w3-73-charger3/run.sh
```
