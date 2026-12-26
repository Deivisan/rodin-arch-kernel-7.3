# w6-73-modem6 — arbitragem de propostas do modem

Lane offline, **NAO-FLASHABLE, HW=0**: julga o escalonamento
sintético de propostas somente-leitura concorrentes (leases
shared/exclusive, concorrência, wait-for/deadlock, fairness,
cooldown pós-exceção). Nada aqui abre canal CCCI, lê NVRAM,
reseta, vota power ou executa o manifesto.

- `modem6_matrix.py` — recursos/acessos, políticas e limites.
- `modem6_checker.py` — checker fail-closed + CLI
  (0 PASS, 1 FAIL, 2 entrada ilegível/ausente).
- `fixtures/` — casos `pass-*`/`fail-*` com veredito esperado.

Detalhe e relação com w1–w5: `docs/swarm/w6-73-modem6.md`.
Passar no checker **não autoriza** executar nada no aparelho.
