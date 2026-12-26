# w9-73-erofs9 — rootfs EROFS ro + overlay tmpfs + verity (offline)

**NAO-FLASHABLE, HW=0, `authorizes=false`.** Contrato declarado, nada
montado/gerado/executado. Ver `docs/swarm/w9-73-erofs9.md`.

```sh
python3 -B erofs9_gen_fixtures.py --check
python3 -B erofs9_checker.py manifest.json fixtures/pass_*.json
./run.sh
```
