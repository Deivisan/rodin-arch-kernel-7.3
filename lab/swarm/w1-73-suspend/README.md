# w1-73-suspend — NAO-FLASHABLE

Fundação suspend/resume do kernel 7.3 no rodin (MT6899): inventário de
estados, fontes de wakeup, gates e parsers somente-leitura, tudo
fail-closed. `authorizes=false` sempre; nenhum flash/reboot/rtcwake/
escrita em `/sys/power/state` ou wakealarm.

```sh
python3 checker.py spec.json fixtures/*.json
python3 -m unittest discover -s ../../../tests -p 'test_swarm_w1_73_suspend.py' -v
```

Só s2idle é desenho plausível. Deep/shallow/disk, SPM/DRAM self-refresh,
RTC wake-cap/IRQ e as 9 fontes de wakeup seguem não provados no rodin
7.3; medições de consumo/latência/taxa são `null` até medição real RO +
OK explícito do Deivison.
