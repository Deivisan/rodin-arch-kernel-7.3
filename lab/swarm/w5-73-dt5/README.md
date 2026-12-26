# w5-73-dt5 — completamentos das deps desconhecidas e invariância

NAO-FLASHABLE, HW=0, `authorizes=false`, `plan_current=[]`.
Eixo novo vs w1–w4 dt: estrutura desconhecida (12 nós, 100 arestas
potenciais, 2^100 completamentos) e o que vale em todos eles — os 13
nós seguem bloqueados (52–292 bloqueios), ciclo é possível, ordem
topológica não é garantida. Detalhe em `docs/swarm/w5-73-dt5.md`.

- `dt5_facts.py` — fatos transcritos (idênticos w1–w4)
- `dt5_model.py` — completamentos, invariantes, contingentes
- `dt5_validate.py` — validação fail-closed (tipos estritos)
- `dt5_checker.py` — CLI rc 0/1/2; `design.json` derivado congelado;
  `fixtures.json` 38 negativas, todas recusadas

```sh
python3 lab/swarm/w5-73-dt5/dt5_checker.py lab/swarm/w5-73-dt5/design.json \
  --fixtures lab/swarm/w5-73-dt5/fixtures.json
python3 -m unittest tests.test_swarm_w5_73_dt5
```
