# w8-73-gates8

Custódia temporal da evidência G0–G5 do kernel 7.3 rodin/MT6899:
cadeia de elos hash, anti-replay (nonce único), frescor/expiração,
tolerância de relógio futuro e revogação. NAO-FLASHABLE, HW=0,
`authorizes=false`, nenhum gate cumprido.

- `gates8_policy.py` — constantes, elo, frescor, parse de timestamp.
- `gates8_checker.py` — checker fail-closed (exit 0 só no teto bloqueado).
- `gates8_gen.py` — regenera `matriz.json` + `fixtures/` deterministicamente.
- `matriz.json` — estado real: G0–G5 `nao-cumprido`, cadeia sintética rotulada.
- `fixtures/` — 1 pass + negativas `fail-*.json`.

Detalhe em `docs/swarm/w8-73-gates8.md`; testes em
`tests/test_swarm_w8_73_gates8.py`.
