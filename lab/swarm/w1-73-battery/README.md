# w1-73-battery — bateria/fuel-gauge 7.3 fundacao (offline, NAO-FLASHABLE)

NO_GO_BATTERY, authorizes_load=false, authorizes_flash=false, prova_hw=0.
Docs: matriz-gate-evidencia.json (12 gates x 5 evidencias = 60 celulas),
sinais-bateria.json (12 sinais, todos valor=null), limiares-desconhecidos.json
(10 limiares, todos valor=null). Checker multi-doc fail-closed + 18 fixtures
adversariais. Lane distinta de w1-73-charger: aqui e FG/SOC/SOH/NTC/shutdown,
nao TCPC/PD/AICR; o acoplamento charger<->FG e gate proprio.

```bash
python3 -B lab/swarm/w1-73-battery/check_battery.py
python3 -B -m unittest tests/test_swarm_w1_73_battery.py -v
```
