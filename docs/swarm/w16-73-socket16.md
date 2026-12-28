# w16-73-socket16 — socket: desenho de presença (BLOCKED)

> **Registro histórico (superseded):** o placar citado neste arquivo, 54/190 stale, é da época da lane; o vigente é **85,26% @04c4667 (162/190 @04c4667)**, teto 88,95% @04c4667, HW=0 — ver `docs/GATES-E-PLACAR.md`.

Kernel 7.3, rodin/MT6899. **NAO-FLASHABLE, HW=0, authorizes=false,
placar 54/190** (esta lane não move o placar).

## Eixo

Desenho de presença de socket sem conexão alegada. Superfícies
(`socket(2)`, AF_UNIX, AF_INET, AF_INET6, AF_NETLINK, `socketpair(2)`),
opções (SO_REUSEADDR, SO_KEEPALIVE, SO_RCVBUF, TCP_NODELAY,
SO_PASSCRED, MSG_NOSIGNAL), operações (criar, bind, listen, accept,
connect, sendmsg/recvmsg, shutdown) e consumidores (systemd socket
activation, dbus, pipewire, navegador) são vocabulário de perguntas:
presença/suporte/efeito ficam `null`, endereço e porta ficam `null`,
e `conexao`/`executada`/`acao_tomada` ficam `NAO-ALEGADO` — nem
conexão estabelecida nem recusada é afirmada, e nenhum endereço real
entra na lane.

## Matriz

`lab/swarm/w16-73-socket16/socket16_model.py` é o modelo canônico;
`inventario.json` é gerado dele. Cobertura = 59 perguntas null
(6 superfícies×3 + 7 células de config + 6 opções×2 + 7 operações×2
+ 4 consumidores×2), contagem de perguntas, não de provas.

## Checker fail-closed

`socket16_check.py` (stdlib, offline, somente leitura) reprova chave
extra/ausente, bool no lugar de int, `"false"` no lugar de false,
presença preenchida (true ou false), conexão alegada ou negada,
endereço/porta preenchidos, número fora da allowlist
(placar/hw/cobertura — porta não entra), placar inflado, cobertura
divergente, OK forjado no travamento e vazamento (IP, caminho-home,
cache, segredo). Fixtures negativas em `fixtures/fail_*.json`.

## Travas

Sem flash, sem push por esta lane, sem abrir socket, sem conectar,
sem executar em hardware. Flip só com OK explícito do Deivison em
bloco único com ação nomeada e data — hoje tudo `false`/`null`.
