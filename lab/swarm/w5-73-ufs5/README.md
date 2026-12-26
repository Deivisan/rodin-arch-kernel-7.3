# w5-73-ufs5

Checker fail-closed UFS (ufshcd-mtk) de **topologia de LUs + layout
de partições** (rodin/MT6899, Linux 7.3). NAO-FLASHABLE: não abre
dispositivo, não faz query, não escreve em UFS, não executa o
manifesto — e nem aceita operações/alvos/caminhos no manifesto.

```sh
# fixtures são wrappers {name, expect, manifest}; a CLI recebe o manifesto puro:
python3 -c "import json;print(json.dumps(json.load(open('fixtures/pass-layout-base.json'))['manifest']))" > /tmp/m.json
python3 ufs5_checker.py /tmp/m.json
python3 -m pytest ../../../tests/test_swarm_w5_73_ufs5.py -q
```

Ver `docs/swarm/w5-73-ufs5.md`.
