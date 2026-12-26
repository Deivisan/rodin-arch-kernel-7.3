# w2-73-modem2

Checker fail-closed de *plano* de inspecao do modem (rodin/MT6899,
Linux 7.3): ordem de fases, canais CCCI, skew de firmware do MD e
politica de excecao sem auto-reset. NAO-FLASHABLE: nao abre canal,
nao reseta o MD nem executa o manifesto. Complementa a w1-73-modem
(operacoes/alvos); ver `docs/swarm/w2-73-modem2.md`.

```sh
# fixtures sao wrappers {name, expect, manifest}; a CLI recebe o manifesto puro:
python3 -c "import json;print(json.dumps(json.load(open('fixtures/pass-plano-completo.json'))['manifest']))" > /tmp/m.json
python3 checker.py /tmp/m.json
python3 -m pytest ../../../tests/test_swarm_w2_73_modem2.py -q
```
