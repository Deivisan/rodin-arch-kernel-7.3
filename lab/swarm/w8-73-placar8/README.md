# w8-73-placar8 — hash-chain de custódia do placar 7.3

NAO-FLASHABLE, 28,42% offline = 54/190, HW 0/190, `authorizes=false`.
Delta só com prova; esta lane é delta 0. Ver `docs/swarm/w8-73-placar8.md`.

- `placar8_core.py` — validação fail-closed da cadeia (módulo único `placar8_`)
- `check_placar8.py` — checker rc=0 PASS / rc=3 BLOCKED (manifest + fixtures + scan da lane)
- `placar8_gen_fixtures.py` — regenera `manifest.json` + `fixtures/{pass,fail}/`
- `run.sh` — checker + testes
