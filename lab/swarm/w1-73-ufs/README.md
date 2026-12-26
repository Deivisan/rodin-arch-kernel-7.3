# w1-73-ufs

Checker fail-closed UFS (ufshcd-mtk) para propostas de inspecao
somente-leitura (rodin/MT6899, Linux 7.3). NAO-FLASHABLE: nao abre
dispositivo, nao faz query, nao escreve em UFS, nao executa o manifesto.

```sh
# fixtures sao wrappers {name, expect, manifest}; a CLI recebe o manifesto puro:
python3 -c "import json;print(json.dumps(json.load(open('fixtures/pass-hash-vbmeta-duplo.json'))['manifest']))" > /tmp/m.json
python3 checker.py /tmp/m.json
python3 -m pytest ../../../tests/test_swarm_w1_73_ufs.py -q
```

Ver `docs/swarm/w1-73-ufs.md`.
