# w8-73-vpu8 — ciclo de vida sessão/buffer/fence (BLOCKED)

NAO-FLASHABLE, HW=0, `authorizes=false`. Eixo temporal novo vs lanes
vpu anteriores; ver `docs/swarm/w8-73-vpu8.md`.

```sh
python3 -B lab/swarm/w8-73-vpu8/vpu8_check.py lab/swarm/w8-73-vpu8/inventario.json
python3 -B -m unittest tests/test_swarm_w8_73_vpu8.py -v
lab/swarm/w8-73-vpu8/run.sh
```
