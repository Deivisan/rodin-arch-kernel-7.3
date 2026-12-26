# w7-73-gps7

Checker fail-closed GNSS w7 gps7 (superfície de exposição:
debug/log/SELinux/ueventd/init/coexistência/wakelock, só classes de
estado seguro) para propostas somente-leitura do GPS (rodin/MT6899,
Linux 7.3). NAO-FLASHABLE: não abre dispositivo, não lê log/debugfs,
não liga RF, não coleta localização nem executa o manifesto.

```sh
python3 -m pytest ../../../tests/test_swarm_w7_73_gps7.py -q
```

Fixtures são wrappers `{name, expect, manifest}`; a CLI
(`gps7_checker.py MANIFESTO.json`) recebe o manifesto puro.
Ver `docs/swarm/w7-73-gps7.md`.
