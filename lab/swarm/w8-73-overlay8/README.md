# w8-73-overlay8 — pilha/composição de overlays fail-closed (7.3)

**NAO-FLASHABLE, HW=0, `authorizes=false`, verdict BLOCKED.**
Offline, stdlib apenas. Sem push nesta lane.

Eixo novo: o w1-73-overlay validou **um** dtbo isolado; aqui valida-se
a **composição** — vários dtbo em ordem sobre a mesma base: ordem de
aplicação, dependência de símbolos entre overlays, ciclo, fornecedor
duplicado, sombreamento de símbolo da base e sobrescrita silenciosa
de propriedade.

- `matriz.json` — canônica: pilha `NAO_EXTRAIDO`, tudo null, gates
  `NAO-RODADO`. Nenhuma pilha real do rodin é afirmada.
- `overlay8_checker.py` — schema + travas + composição (fail-closed;
  qualquer dúvida = FAIL, exit 1; sem argumentos = exit 2).
- `overlay8_grafo.py` — grafo puro: ciclo/topologia, fornecedores,
  conflitos de alvo na ordem de aplicação.
- `fixtures/` — 31 JSON de 1 linha: 4 pass de forma (sintéticas) +
  27 fail, um motivo cada.
- `run.sh` — checker na matriz + fixtures pass.

Uso: `./run.sh` ou `python3 overlay8_checker.py <arquivo.json> [...]`.
Testes: `python3 -m unittest tests.test_swarm_w8_73_overlay8` (da raiz).
Detalhe e política: `docs/swarm/w8-73-overlay8.md`.
