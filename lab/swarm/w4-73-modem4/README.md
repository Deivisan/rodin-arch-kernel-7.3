# w4-73-modem4

Checker fail-closed de *comparativo* baseline x candidate do modem
(rodin/MT6899, Linux 7.3): comparabilidade das janelas, resumos
coerentes, regressão calculada contra tolerâncias apertadas,
veredito declarado conferido e retenção só de metadado redigido.
NAO-FLASHABLE: não abre canal, não reseta o MD, não promove
candidate nem executa o manifesto. Complementa w1-73-modem
(operações), w2-73-modem2 (plano) e w3-73-modem3 (janela); ver
`docs/swarm/w4-73-modem4.md`.

```sh
# fixtures sao wrappers {name, expect, manifest}; a CLI recebe o manifesto puro:
python3 -c "import json;print(json.dumps(json.load(open('fixtures/pass-comparativo-completo.json'))['manifest']))" > /tmp/m.json
python3 modem4_checker.py /tmp/m.json
python3 -m pytest ../../../tests/test_swarm_w4_73_modem4.py -q
```
