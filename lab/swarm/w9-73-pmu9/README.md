# w9-73-pmu9 — PMU/perf paranoid (offline, NAO-FLASHABLE)

Veredito `NO_GO_PMU9`, `prova_hw=0`, `authorizes_flash=false`,
`authorizes_probe=false`, `authorizes_write=false`. Taxonomia
genérica de níveis paranoid e classes de evento; PMU/eventos/ITS do
rodin MT6899 são `null`, sem ITS usado, baixar paranoid proibido.

```bash
python3 -B lab/swarm/w9-73-pmu9/pmu9_checker.py
python3 -B -m unittest tests/test_swarm_w9_73_pmu9.py -v
```
