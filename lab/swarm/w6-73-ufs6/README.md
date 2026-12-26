# w6-73-ufs6

Checker fail-closed UFS (ufshcd-mtk) de **envelope HBA × link
negociado** (rodin/MT6899, Linux 7.3). NAO-FLASHABLE, HW=0: não
abre dispositivo, não faz query, não escreve em UFS, não executa o
manifesto — e nem aceita operações/alvos/caminhos no manifesto.

```sh
# fixtures são wrappers {name, expect, manifest}; a CLI recebe o manifesto puro:
python3 -c "import json;print(json.dumps(json.load(open('fixtures/pass-envelope-base.json'))['manifest']))" > /tmp/m.json
python3 ufs6_checker.py /tmp/m.json
python3 -m pytest ../../../tests/test_swarm_w6_73_ufs6.py -q
```

Ver `docs/swarm/w6-73-ufs6.md`.
