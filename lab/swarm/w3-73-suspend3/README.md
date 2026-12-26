# w3-73-suspend3 — NAO-FLASHABLE

Terceira dimensão do suspend 7.3/rodin (MT6899): sequenciamento de
fases, abort/rollback, freeze, corrida de wakeup_count, wakelocks,
ordem device-PM, noirq, falha de resume, suspend_stats somente-leitura,
relógios/alarmtimer e regressão sintética. `authorizes=false` sempre;
zero executar suspend, escrita em estado/wakealarm/contador/wakelock,
flash/reboot/UFS ou playback DL0.

```sh
python3 check_suspend3.py matriz.json
bash run.sh
python3 -m unittest discover -s ../../../tests -p 'test_swarm_w3_73_suspend3.py' -v
```

Matriz de 12 dimensões (5 quarentena, abort crítico) em `matriz.json`;
1 fixture pass + 32 fail de 1 defeito, todas bloqueadas pelo checker
fail-closed. Medições são `null`; log sintético não prova hardware.
Sem push nesta lane.
