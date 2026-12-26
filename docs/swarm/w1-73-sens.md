# swarm w1-73-sens — calibração/bias × evento de ciclo × armazenamento (7.3, NAO-FLASHABLE)

NAO-FLASHABLE, HW=0, fail-closed, `authorizes=false`, sem escrita de
calibração/NVRAM/persist e sem carga de sensorhub. Contexto: as lanes
sens anteriores fecharam pose/mount (sens3–sens6), lifecycle SCP e
timestamp/sync (sens7–sens8), pose narrowing (sens9) e as matrizes
sensor×canal e canal×operação com `unit=null` (sens10–sens11). Faltava
o eixo **persistência da calibração**: mesmo com pose e unidade um dia
provadas, ninguém provou onde o bias/offset mora nem a que eventos ele
sobrevive. Esta lane cruza **6 sensores × 8 eventos × 6 armazenamentos
= 288 células** (240 applicable + 48 non_applicable).

## Eixos

- Sensores e calibração candidata: accel `offset_xyz`, gyro
  `bias_xyz`, mag `hard_iron_xyz`, als `gain_offset`, proximity
  `threshold_hysteresis`, timestamp **non_applicable** (relógio não
  calibra; herdar offset de outro sensor é proibido).
- Eventos: `probe`, `suspend`, `resume`, `scp_restart`, `reboot`,
  `ota_update`, `factory_reset`, `sensor_replace`.
- Armazenamentos candidatos: `none`, `scp_ram`, `iio_offset_attr`,
  `vendor_nvram`, `persist_partition`, `userspace_file`;
  `selected_store=null` em todas as células.

## Armadilhas (uma por evento e por armazenamento, na célula)

- `value=null`, `survives=null`, `applied=null` em tudo:
  `zero_is_neutral=false` (bias 0 afirma neutralidade sem prova),
  `file_exists_proves_read=false` (arquivo em persist/userspace não
  prova que o SCP lê no boot), `survival_infers_other_event=false`
  (sobreviver a suspend, com RAM viva, não prova reboot; `scp_restart`
  não equivale a nenhum dos dois), `transfers_to_new_chip=false`
  (calibração do chip antigo não transfere ao substituto).
- OTA preservar a partição não prova formato compatível; factory
  reset não prova apagar NVRAM vendor; attr IIO existir não prova
  escrita nem leitura pelo SCP; resume OK não prova bias restaurado.

## Gates e prova exigida

12 gates pending sem evidência (pose HW, unidade accel/gyro/mag, ALS
cobre/descobre, chip proximity, dono e formato/versão do store,
sobrevivência a suspend e a reboot em HW, `scp_restart` em HW, OK
explícito do Deivison) e 5 requisitos pending (valor só com prova HW,
zero não é neutro, sem herança entre sensores, sem transferência de
chip, persistência provada por evento separadamente).
`selected=null`, `unit=null`, `proof=false`, `authorizes=false` em
todos os níveis.

## Validação

- `sens_check.py`: PASS — 288 células (240 applicable + 48
  non_applicable), igualdade estrita com o recomputado (bool≠int,
  `"false"`≠false, 0≠null, chave extra rejeita), 28 fixtures
  negativas rejeitadas (≥12 exigidas).
- `tests/test_swarm_w1_73_sens.py`: ≥12 testes — contrato, nulls,
  matriz, armadilhas, timestamp non_applicable, fixtures via subTest.

Sem merge/delete/force/flash/reboot/UFS/DL0/escrita no rodin.
