# w1-73-modem

Checker fail-closed CCCI/CCIF + NVRAM sagrada para propostas de
inspecao somente-leitura do modem (rodin/MT6899, Linux 7.3).
NAO-FLASHABLE: nao abre dispositivo nem executa o manifesto.

```sh
# fixtures sao wrappers {name, expect, manifest}; a CLI recebe o manifesto puro:
python3 -c "import json;print(json.dumps(json.load(open('fixtures/pass-hash-nvram-duplo.json'))['manifest']))" > /tmp/m.json
python3 checker.py /tmp/m.json
python3 -m pytest ../../../tests/test_swarm_w1_73_modem.py -q
```

Fixtures sao wrappers `{name, expect, manifest}`; a CLI recebe o
manifesto puro. Ver `docs/swarm/w1-73-modem.md`.
