# prox0015-lane02-gpu — objeto Panthor fail-closed

```sh
python3 check_panthor_objeto.py                 # manifesto (PASS esperado)
python3 check_panthor_objeto.py fixtures/fail_compile_pass.json  # FAIL esperado
python3 -m unittest discover -s ../../../tests -p 'test_swarm_prox0015_lane02_gpu.py' -v
```

Estado honesto: TODO/NAO-RODADO, gpu disabled, 153/190 REFUTADO/STALE
(nunca placar vigente; sem % nova fechada), HW=0/190, NAO-FLASHABLE. Ver `docs/swarm/prox0015-lane02-gpu.md`.
