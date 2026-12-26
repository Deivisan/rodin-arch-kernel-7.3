# w9-73-cpuidle9 — estados idle PSCI (offline)

NAO-FLASHABLE, HW=0, `authorizes=false`, placar 54/190. Desenho de
estados idle (WFI, core power-down PSCI, cluster/system hipoteticos)
sem nenhum estado alegado: latencia/residencia `null`, cluster
power-down nunca alegado, `rtcwake` proibido.

```sh
sh run.sh
python3 -B -m unittest ../../../../tests/test_swarm_w9_73_cpuidle9.py -v
```
