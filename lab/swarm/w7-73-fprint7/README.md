# w7-73-fprint7 — checker sessão TEE fingerprint fail-closed (7.3)

**NAO-FLASHABLE, HW=0, `authorizes=false`, verdict BLOCKED.**
Offline, stdlib apenas. Sem push nesta lane. Cadastro (enroll) só
com OK explícito do dono — nesta lane, nunca.

- `matriz.json` — canônica: sessão `NAO_EXTRAIDO`, tudo null,
  gates `NAO-RODADO` (sessão real não extraída).
- `fprint7_regras.py` / `fprint7_io.py` / `fprint7_check.py` —
  módulos únicos prefixados: política, JSON estrito e validação da
  sessão (máquina de estados sem cadastro, canal TEE, quadro SPI,
  anti-replay, lockout/backoff, timeouts) + privacidade. Eixo
  distinto da w1 (descrição) e da w3 (sequenciamento). Qualquer
  dúvida = FAIL (exit 1); sem argumentos = exit 2.
- `fixtures/` — 51 JSON de 1 linha: 4 pass de forma (sintéticas,
  não são a sessão do rodin) + 47 fail, um motivo cada.
- `run.sh` — roda o checker na matriz + fixtures pass.

Uso: `./run.sh` ou `python3 fprint7_check.py <arquivo.json> [...]`.
Testes: `python3 -m unittest tests.test_swarm_w7_73_fprint7` (da raiz).
Detalhe e política: `docs/swarm/w7-73-fprint7.md`.
