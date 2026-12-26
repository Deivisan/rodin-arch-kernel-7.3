# w4-73-ufs4

Checker fail-closed UFS (ufshcd-mtk) de **série temporal** de
snapshots de estado (rodin/MT6899, Linux 7.3). NAO-FLASHABLE: não
abre dispositivo, não faz query, não escreve em UFS, não executa o
manifesto — e nem aceita operações/alvos no manifesto.

```sh
# fixtures são wrappers {name, expect, manifest}; a CLI recebe o manifesto puro:
python3 -c "import json;print(json.dumps(json.load(open('fixtures/pass-serie-tres.json'))['manifest']))" > /tmp/m.json
python3 ufs4_checker.py /tmp/m.json
python3 -m pytest ../../../tests/test_swarm_w4_73_ufs4.py -q
```

Ver `docs/swarm/w4-73-ufs4.md`.
