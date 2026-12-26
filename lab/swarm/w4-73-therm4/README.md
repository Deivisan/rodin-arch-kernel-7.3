# w4-73-therm4 — escala mC + escrita sysfs fechada (desenho, HW=0)

NAO-FLASHABLE. Checker fail-closed: toda temperatura é **mC inteiro**
(fator 1000, sem arredondar) e a superfície de escrita térmica
(`mode`/`emul_temp`/`trip_point_*_temp`/`cur_state`/`governor`) está
**fechada** (`null`). PASS não autoriza flip/enable/escrita
(`authorizes_flip=false` sempre).

```sh
python3 check_escala_escrita.py atual-escala-fechada.json        # PASS
python3 check_escala_escrita.py fixtures/emul-temp-escrita.json --json  # FAIL, exit 1
python3 -m unittest tests.test_swarm_w4_73_therm4                # da raiz do repo
```

Estado travado: LVTS/zonas `cpu-thermal`+`gpu-thermal` `disabled`,
trips de desenho 75000/95000/105000 mC, crit placeholder 125000 ×
vivo 119000 mC (delta +6000 recalculado, nenhum adotado),
`cooling_maps=[]`. Detalhe em `docs/swarm/w4-73-therm4.md`.
