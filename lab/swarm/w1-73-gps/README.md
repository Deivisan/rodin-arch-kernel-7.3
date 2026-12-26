# w1-73-gps

Checker fail-closed GNSS/connsys + NVRAM sagrada para propostas de
inspecao somente-leitura do GPS (rodin/MT6899, Linux 7.3).
NAO-FLASHABLE: nao abre dispositivo, nao liga RF, nao coleta
localizacao nem executa o manifesto.

```sh
python3 -m pytest ../../../tests/test_swarm_w1_73_gps.py -q
```

Fixtures sao wrappers `{name, expect, manifest}`; a CLI
(`checker.py MANIFESTO.json`) recebe o manifesto puro.
Ver `docs/swarm/w1-73-gps.md`.
