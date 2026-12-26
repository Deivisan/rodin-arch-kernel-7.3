# w7-73-mailbox7 — FSM temporal mailbox/IPI (NAO-FLASHABLE, HW=0)

Linux 7.3 rodin/MT6899, **HW=0, authorizes=false, flashable=false**.
Owns só `lab/swarm/w7-73-mailbox7/**`, este doc e
`tests/test_swarm_w7_73_mailbox7.py`. Sem push/flash/IPI real nesta lane.

## Eixo novo

Anteriores: w1 topologia controlador/canal/shmem; w6 inventário
produtor×consumidor; w6-mailbox2 grafo/taxonomia de órfãos/DAG;
w14-mailbox3 matriz canal×protocolo×gate/quarentena. Esta lane é
**temporal**: dado um trace sintético de eventos por canal, a sequência
é uma história possível de um mailbox com um outstanding por vez — ou
esconde ACK obsoleto, seq reusado, retry não-idempotente, send em
suspend, resume sem handshake, restart que não invalida pendentes?

## FSM (fail-closed, `mailbox7_fsm.py`)

Estados: `unprobed→probed→ready→inflight→ready` (ack) /
`inflight→timedout→inflight` (retry, mesmo seq, ≤2) /
`timedout→ready` (drain abandona outstanding) /
`ready→suspended→probed` (resume exige novo `ready`) /
qualquer probado `→probed` via `restart` / `→removed` (terminal).

- Envelope exato: lane/kernel, `flashable=false`, `authorizes=false`,
  `hw_evidence=0` int (bool reprova), sem chave ausente/desconhecida.
- Canal: nome único, kind em {scp-ipi,gpueb,gce,modem-ccif,adsp-ipic},
  `bound` bool estrito; unbound ⇒ trace vazio, bound ⇒ trace não-vazio.
- **Modem CCIF UNBOUND (como no 6.6)**: kind `modem-ccif` exige
  `bound=false` e trace vazio — promover a bound ou registrar
  probe/send é FAIL; mailbox não é atalho para CCCI/CCIF.
- Tempo `t_ms` estritamente crescente por canal; ACK ≤5000 ms do
  (re)send; `seq` int≥1 só em send/ack/timeout/retry, `null` no resto.
- `seq` estritamente crescente por epoch (reuso/regressão reprova);
  ack/timeout/retry só do outstanding exato; um outstanding por vez.
- `epoch`: constante, exceto `restart` que avança exatamente +1,
  limpa outstanding e reseta seq — evento/ACK de epoch anterior
  (stale) reprova; salto de epoch reprova.
- Suspend só em `ready` (drenado); send em suspend/inflight/probed
  reprova; evento após `remove` reprova.

## Limites honestos

Traces e constantes (deadline 5000 ms, 2 retries, 1 outstanding) são
**modelo sintético de revisão**, não fato do MT6899 nem do protocolo
vendor SCP/GPUEB/GCE/ADSP. Checker verde prova só coerência temporal
do trace; não prova probe, firmware, IRQ, IPI nem canal vivo.
Continua NAO-FLASHABLE até prova em hardware com OK explícito do
Deivison, em lane separada.

## Verificação

29 fixtures (3 pass: mínimo, multi com suspend/resume+restart+CCIF
unbound, retry/drain; 26 fail de um defeito) via `./run.sh` e
`tests/test_swarm_w7_73_mailbox7.py` (14 testes: fixtures, tipos
estritos, CCIF, epoch stale, retry, suspend/resume, deadline, CLI rc
0/1/2, sem IP/caminho-home, módulos `mailbox7_*`).
