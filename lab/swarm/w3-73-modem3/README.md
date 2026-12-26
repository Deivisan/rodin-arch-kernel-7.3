# w3-73-modem3

Checker fail-closed de *janela de observacao* do modem (rodin/MT6899,
Linux 7.3): amostragem limitada, fontes/contadores de metadado,
grafo de transicoes do MD sem ciclo/auto-restart e relatorio com
tempo relativo. NAO-FLASHABLE: nao abre canal, nao reseta o MD, nao
vota power nem executa o manifesto. Complementa w1-73-modem
(operacoes/alvos) e w2-73-modem2 (plano); ver
`docs/swarm/w3-73-modem3.md`.

```sh
# fixtures sao wrappers {name, expect, manifest}; a CLI recebe o manifesto puro:
python3 -c "import json;print(json.dumps(json.load(open('fixtures/pass-janela-completa.json'))['manifest']))" > /tmp/m.json
python3 checker.py /tmp/m.json
python3 -m pytest ../../../tests/test_swarm_w3_73_modem3.py -q
```
