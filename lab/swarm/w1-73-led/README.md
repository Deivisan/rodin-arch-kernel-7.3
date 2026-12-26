# w1-73-led — LED Linux 7.3 (offline, NAO-FLASHABLE)

Fundação offline: matriz gate×evidência (12×5=60, tudo `ausente`),
canais hipotéticos não confirmados e limites todos `null`.
Nenhum controller/chip inventado — a árvore 7.3 não traz evidência LED
nesta lane. Ver `docs/swarm/w1-73-led.md`.

```bash
python3 -B lab/swarm/w1-73-led/check_led.py
python3 -B -m unittest tests/test_swarm_w1_73_led.py -v
```
