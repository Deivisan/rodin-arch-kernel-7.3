# w1-73-net

Checker fail-closed de rede (CCMNI/WLAN-CONNINFRA/RNDIS) para
propostas de inspecao somente-leitura (rodin/MT6899, Linux 7.3).
NAO-FLASHABLE: nao abre socket/dispositivo nem executa o manifesto.

```sh
# fixtures sao wrappers {name, expect, manifest}; a CLI recebe o manifesto puro:
python3 -c "import json;print(json.dumps(json.load(open('fixtures/pass-ccmni-contadores.json'))['manifest']))" > /tmp/m.json
python3 checker.py /tmp/m.json
python3 -m pytest ../../../tests/test_swarm_w1_73_net.py -q
```

Fixtures sao wrappers `{name, expect, manifest}`; a CLI recebe o
manifesto puro. Ver `docs/swarm/w1-73-net.md`.
