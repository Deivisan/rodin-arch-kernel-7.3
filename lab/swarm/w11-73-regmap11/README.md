# w11-73-regmap11 — desenho regmap cache/volatile (offline, BLOCKED, HW=0)

Checker fail-closed do desenho de config regmap (cache_type
none/flat/rbtree/maple, stride, max_register, flag masks, conjuntos
readable/writeable/volatile/precious). Registradores reais null
(`NAO_EXTRAIDO` honesto); desenho só sintético de forma.
`authorizes=false` sempre; NAO-FLASHABLE.

- `regmap11_model.py` — constantes, JSON estrito e derivado.
- `regmap11_checker.py` — validação + CLI (exit 0=PASS, 1=FAIL, 2=IO).
- `matriz.json` — canônica `NAO_EXTRAIDO` (registradores null).
- `fixtures/` — 4 pass + 29 fail de 1 motivo.
- `run.sh` — matriz + fixtures pass.

Detalhe em `docs/swarm/w11-73-regmap11.md`; testes em
`tests/test_swarm_w11_73_regmap11.py`.
