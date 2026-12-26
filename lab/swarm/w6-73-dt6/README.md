# w6-73-dt6 — corrupção silenciosa da transcrição DT

NAO-FLASHABLE, HW=0, `authorizes=false`, `plan_current=[]`.
Eixo novo vs w1–w5 dt: integridade da transcrição (22 nós × 5 campos,
242 corrupções simples, 28.963 pares) contra detectores por invariantes
agregadas L0–L4. Distância silenciosa mínima: L0=1, L1–L3=2
(678→41→38 pares silenciosos), L4 exato sem silencioso. Nenhum dos 38
silenciosos L3 vira o blocked-set nem autoriza; checksum ponderado por
índice detecta 38/38. Detalhe em `docs/swarm/w6-73-dt6.md`.

- `dt6_facts.py` — fatos transcritos (w1–w5 + `reg_present` da w1)
- `dt6_model.py` — corrupções, detectores aninhados, checksum
- `dt6_validate.py` — validação fail-closed (tipos estritos)
- `dt6_checker.py` — CLI rc 0/1/2; `design.json` derivado congelado;
  `fixtures.json` 38 negativas, todas recusadas

```sh
python3 lab/swarm/w6-73-dt6/dt6_checker.py lab/swarm/w6-73-dt6/design.json \
  --fixtures lab/swarm/w6-73-dt6/fixtures.json
python3 -m unittest tests.test_swarm_w6_73_dt6
```
