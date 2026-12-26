# w7-73-mailbox7 — FSM temporal mailbox/IPI (7.3, NAO-FLASHABLE, HW=0)

Eixo: ciclo de vida/epoch/seq/ACK/retry/suspend/restart (não topologia,
inventário, grafo-órfão nem matriz-quarentena das lanes anteriores).
`mailbox7_fsm.py` + CLI `mailbox7_check.py` + `fixtures/` (3 pass, 26 fail).
Rodar: `./run.sh`. Doc: `docs/swarm/w7-73-mailbox7.md`.
Travas: authorizes=false, sem IPI real/send, CCIF modem UNBOUND, zero flash.
