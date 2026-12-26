# w3-73-ufs3

Checker fail-closed UFS (ufshcd-mtk) de **coerência cruzada** de
cadeias de evidência somente-leitura (rodin/MT6899, Linux 7.3).
NAO-FLASHABLE: não abre dispositivo, não faz query, não escreve em
UFS, não executa o manifesto.

```sh
# fixtures são wrappers {name, expect, manifest}; a CLI recebe o manifesto puro:
python3 -c "import json;print(json.dumps(json.load(open('fixtures/pass-cadeia-completa.json'))['manifest']))" > /tmp/m.json
python3 checker.py /tmp/m.json
python3 -m pytest ../../../tests/test_swarm_w3_73_ufs3.py -q
```

Ver `docs/swarm/w3-73-ufs3.md`.
