# w7-73-pmic7 — evdev mtk-pmic-keys (offline, BLOCKED, HW=0)

Checker fail-closed da semântica temporal evdev (press/release,
SYN_REPORT, long-press, chord, stuck-key) do `mtk-pmic-keys`
(event2, KEY 114/115/116 no 6.6; não transfere para 7.3).
`authorizes=false` sempre; NAO-FLASHABLE.

- `pmic7_model.py` — constantes, JSON estrito e derivado do trace.
- `pmic7_checker.py` — validação + CLI (exit 0=PASS, 1=FAIL, 2=IO).
- `matriz.json` — canônica `SEM_CAPTURA_73` (trace vazio honesto).
- `fixtures/` — 2 pass + 26 fail de 1 motivo.
- `run.sh` — matriz + fixtures pass.

Detalhe em `docs/swarm/w7-73-pmic7.md`; testes em
`tests/test_swarm_w7_73_pmic7.py`.
