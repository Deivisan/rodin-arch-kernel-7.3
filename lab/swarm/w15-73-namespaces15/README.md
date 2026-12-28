# w15-73-namespaces15 — desenho de namespaces offline

> **Registro histórico (superseded):** o placar citado neste arquivo, 54/190 stale, é da época da lane; o vigente é **85,26% @04c4667 (162/190 @04c4667)**, teto 88,95% @04c4667, HW=0 — ver `docs/GATES-E-PLACAR.md`.

NAO-FLASHABLE, HW=0, `authorizes=false`, G0–G5 nenhum cumprido,
placar 54/190 intacto. Presenca de namespaces no 7.3/rodin nao
conferida (`null`), nenhum namespace nem container criado/alegado.
Namespace nao e container nem fronteira de seguranca sozinho;
cgroup (`w9-73-cgroup9`) e LSM (`w9-73-lsm9`) sao referenciados,
nao duplicados.

```sh
python3 lab/swarm/w15-73-namespaces15/namespaces15_gen.py
python3 lab/swarm/w15-73-namespaces15/namespaces15_checker.py
python3 -B -m unittest tests.test_swarm_w15_73_namespaces15 -v
```

Detalhe em `docs/swarm/w15-73-namespaces15.md`.
