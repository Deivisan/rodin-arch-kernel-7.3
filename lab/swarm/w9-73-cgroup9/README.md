# w9-73-cgroup9 — cgroup v2 offline (BLOCKED)

**NAO-FLASHABLE, HW=0, `authorizes=false`, placar 54/190.** Inventário
offline de perguntas sobre controllers cgroup v2, delegação systemd,
limites (nunca alegados aplicados) e pressão de memória vs zram (sem
números inventados) no rodin/MT6899, kernel 7.3. Nada foi lido de
cgroupfs, nada escrito, nada executado em hardware.

- `cgroup9_model.py` — constantes canônicas + `build_inventory()`.
- `cgroup9_check.py` — checker fail-closed (stdlib): `python3 -B cgroup9_check.py inventario.json`
- `inventario.json` — forma BLOCKED pinada; `fixtures/` 1 PASS + negativas.
- `run.sh` — checker + testes da lane.
