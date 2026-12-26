# w14-73-systemd14 — systemd Arch desenho (BLOCKED)

**NAO-FLASHABLE, HW=0, `authorizes=false`, placar 54/190.** Desenho
offline de units systemd para o Arch no rodin/MT6899, kernel 7.3:
units desenhadas sem enable alegado, `rodin-profile`/setpriv apenas
como referência 6.6 não transferida e sem boot alegado. Nada foi
instalado, habilitado ou executado em hardware.

- `systemd14_model.py` — matriz canônica + `build_inventory()`.
- `systemd14_check.py` — checker fail-closed (stdlib): `python3 -B systemd14_check.py inventario.json`
- `systemd14_gerador.py` — regenera `inventario.json` + `fixtures/`.
- `inventario.json` — forma BLOCKED pinada; `fixtures/` 1 PASS + negativas.
- `run.sh` — checker + testes da lane.
