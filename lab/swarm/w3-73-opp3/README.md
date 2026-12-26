# lab/swarm/w3-73-opp3

NAO-FLASHABLE, HW=0, offline. `plano.json` (canônico) + `matriz.json` +
`check_w3_73_opp3.py` fail-closed + fixtures (1 pass, 16 fails de 1 defeito).

```sh
sh lab/swarm/w3-73-opp3/run.sh
python3 -B -m unittest tests/test_swarm_w3_73_opp3.py -v
```

Dono cpufreq não declarado, nenhuma rota habilitada/capaz de probe,
tensão por OPP em lacuna. Enable proibido nesta lane — ver
`docs/swarm/w3-73-opp3.md`.
