# w3-73-gps3

Checker fail-closed GNSS w3 (DT/HAL/power-domain metadado, AGPS/SUPL
e hardware vivo fechados) para propostas somente-leitura do GPS
(rodin/MT6899, Linux 7.3). NAO-FLASHABLE: nao abre dispositivo, nao
liga RF/LNA/TCXO, nao conecta rede, nao coleta localizacao nem
executa o manifesto.

```sh
python3 -m pytest ../../../tests/test_swarm_w3_73_gps3.py -q
```

Fixtures sao wrappers `{name, expect, manifest}`; a CLI
(`checker.py MANIFESTO.json`) recebe o manifesto puro.
Ver `docs/swarm/w3-73-gps3.md`.
