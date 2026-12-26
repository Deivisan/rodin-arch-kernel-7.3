# w15-73-oom15 — desenho OOM/lmkd, presença null (offline)

NAO-FLASHABLE, `NO_GO_OOM15`, `prova_hw=0`,
`authorizes_flash/probe/write=false`. Eixo novo (sem lane OOM/lmkd
anterior na 7.3): desenho de OOM killer/lmkd como modelo offline —
presença de cada componente no rodin é `null` (desconhecida, não
ausente nem presente), matriz de pressão em unidades abstratas
0–100 com ação apenas modelada em ordinal genérico, e **nenhum kill
alegado/executado**, nenhuma vítima/pid, nenhum limiar/adj afirmado.

- `oom15_modelo.py` — constantes, intervalos e contiguidade da matriz.
- `oom15_checker.py` — checker fail-closed multi-doc.
- `presenca.json`, `matriz-pressao.json`, `proibicoes.json` —
  documentos validados em conjunto.
- `fixtures/` — 32 mutações adversariais, todas devem FAIL.

```bash
python3 -B lab/swarm/w15-73-oom15/oom15_checker.py
python3 -B -m unittest tests/test_swarm_w15_73_oom15.py -v
```
