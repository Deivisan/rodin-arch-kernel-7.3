# w9-73-cpuidle9 — estados idle PSCI (offline)

> **Registro histórico (superseded):** o placar citado neste arquivo, 54/190 stale, é da época da lane; o vigente é **85,26% @04c4667 (162/190 @04c4667)**, teto 88,95% @04c4667, HW=0 — ver `docs/GATES-E-PLACAR.md`.

NAO-FLASHABLE, HW=0, `authorizes=false`, placar 54/190. Desenho de
estados idle (WFI, core power-down PSCI, cluster/system hipoteticos)
sem nenhum estado alegado: latencia/residencia `null`, cluster
power-down nunca alegado, `rtcwake` proibido.

```sh
sh run.sh
python3 -B -m unittest ../../../../tests/test_swarm_w9_73_cpuidle9.py -v
```
