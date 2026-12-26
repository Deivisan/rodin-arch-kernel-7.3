# swarm w6-73-sens6 — configuração sensor×knob: faixa/ODR/FIFO/IRQ/wake/power/self-test (7.3)

NAO-FLASHABLE, HW=0, fail-closed, `authorizes=false`, sem escrita de
registrador, sem carga de sensorhub/SCP e sem self-test executado.
Owns: `lab/swarm/w6-73-sens6/**`, este doc,
`tests/test_swarm_w6_73_sens6.py`. Sensores candidatos incertos via
sensorhub/SCP: accel/gyro `LSM6DSVQ`, mag `QMC6308`, ALS `TSL2522`,
proximity chip `null`, timestamp SCP.

## Eixo novo vs sens anteriores

Pose/mount (sens3–sens5, sens9), lifecycle SCP + timestamp/sync
(sens7–sens8), unidade/canal/operação com null (sens10–sens11) e
persistência de calibração (w1 sens) já fecharam seus contratos.
Faltava **configuração**: mesmo com pose e unidade um dia provadas,
ninguém provou faixa, ODR, FIFO, interrupt, wakeup, power ou
self-test de nenhum sensor. Esta lane cruza **6 sensores × 8 knobs
= 48 células** (31 applicable + 17 non_applicable).

Knobs: `full_scale_range`, `odr`, `fifo_mode`, `fifo_watermark`,
`interrupt_route`, `wakeup_source`, `power_mode`, `self_test`.
Applicability: accel 8, gyro 7 (sem wakeup), mag 7 (sem wakeup),
ALS 4 (range/gain, odr, interrupt, power), proximity 5,
timestamp 0 (relógio não tem faixa/FIFO/self-test; herdar knob de
outro sensor é proibido).

## Armadilhas (na célula, uma por knob)

- Candidatos são **tiers abstratos** (`tier_low..tier_max`), nunca
  encoding de registrador: `selected=null`, `register_address=null`,
  `register_value=null` (0 também afirma), `configured=null`,
  `delivered=null` em todas as células.
- Faixa de datasheet ≠ faixa configurada; ODR pedido ≠ taxa entregue
  (batch pode decimar); FIFO no chip ≠ FIFO ligado via sensorhub;
  watermark ≠ entrega de interrupt; pino nomeado no DT ≠ interrupt
  roteado/desmascarado; candidato wake-on-motion ≠ AP acordando do
  suspend; rótulo low-power ≠ comportamento/corrente em suspend;
  self-test candidato ≠ pass — e não se roda offline.
- Mesmo chip candidato não herda configuração: ODR/range do accel
  (`LSM6DSVQ`) não prova os do gyro; mag/ALS são chips separados;
  proximity sem chip não ganha faixa nem wakeup provados.

## Gates e prova exigida

10 gates pending sem evidência (range/ODR readback accel, gyro e
mag, gain/integration ALS, chip/range proximity, FIFO+watermark+
interrupt, wakeup de suspend, corrente/resume power, self-test em
HW, OK explícito do Deivison) e 5 requisitos pending (readback por
sensor, ODR entregue medido, FIFO/interrupt observados, wakeup/
power observados, sem herança de config entre sensores).
`selected=null`, `proof=false`, `authorizes=false` em todos os
níveis; `enable`/`actions` todos `false`.

## Validação

- `sens6_check.py`: PASS — 48 células (31 applicable + 17
  non_applicable), igualdade estrita com o recomputado (bool≠int,
  `"false"`≠false, 0≠null, chave extra rejeita), 40 fixtures
  negativas rejeitadas (≥12 exigidas).
- `tests/test_swarm_w6_73_sens6.py`: 16 testes — contrato, matriz,
  nulls, applicability, chips incertos, sem herança, gates,
  fixtures via subTest, tipos estritos, doc.

Sem push/flash/reboot/UFS/DL0/escrita no rodin nesta lane.
