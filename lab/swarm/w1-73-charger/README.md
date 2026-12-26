# w1-73-charger — charger 7.3 fundacao (offline, NAO-FLASHABLE)

NO_GO_LOAD, authorizes_load=false, authorizes_flash=false, prova_hw=0.
Docs: matriz-gate-evidencia.json (12 gates x 5 evidencias = 60 celulas),
estados-carga.json (12 estados), limites-desconhecidos.json (10 limites,
todos valor=null). Checker multi-doc fail-closed + 16 fixtures adversariais.

```bash
python3 -B lab/swarm/w1-73-charger/check_charger.py
python3 -B -m unittest tests/test_swarm_w1_73_charger.py -v
```
