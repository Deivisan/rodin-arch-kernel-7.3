# w8-73-import8 — plano de importação idempotente (7.3, HW=0)

NAO-FLASHABLE, `authorizes=false`: esta lane não copia, não pusha, não
flasha. Valida offline o plano de importar os staging preservados
(277 dirs declarados) sem perder nem duplicar.

- `import8_checker.py` — fail-closed: bijeção origem→destino, conservação
  `waves` somando 277, conteúdo (sha256) sem duplicar, idempotência
  no-clobber (`copiar` só p/ destino ausente; existente idêntico vira
  `skip_identico`; divergente bloqueia), destino só nos owns
  (`lab/swarm/`, `docs/swarm/`, `tests/`), flags `False` estrito.
- `import8_gen_fixtures.py` — gera `matriz.json`, `fixtures.json`,
  `evidence.example.json` de forma determinística.
- `run.sh` — roda o checker no example e os testes da lane.

Diferença p/ `w1-73-import`: lá o eixo era inventário do snapshot
(totais/sha/colisão de destino); aqui é a validade do plano de cópia
idempotente. Teto: pedir revisão humana; importar exige lane separada
com OK explícito.
