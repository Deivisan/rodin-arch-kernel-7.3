# Swarm w9-73-haptics9 — vibrator/haptics 7.3 (offline)

NAO-FLASHABLE. Veredito: `NO_GO_HAPTICS9_VIBRATOR_HW`,
`authorizes_load/flash/vibrator_write/sysfs_write/evdev_write=false`
(authorizes=false), `flashable=false`, `prova_hw=0` em docs, fixtures,
checker e testes. Nenhum hardware tocado, nenhum motor acionado,
nenhuma escrita evdev/sysfs, nenhum flash/push.

## Eixo novo
Não há docs `*haptic*`/`*vibrat*` anteriores em `docs/swarm/` do 7.3
(verificado nesta lane): eixo novo, sem repetir lanes LED/touch/sens.
O eixo é a fronteira entre as duas interfaces Linux possíveis para
vibrator — **input force-feedback** (evdev, upload/playback de efeito)
× **LED-class vibrator** (`activate`/`duration`) — e o que teria de ser
provado antes de qualquer atuação no rodin/MT6899 no 7.3.

## Chip null honesto
`chip.nome/vendor/barramento/endereco/atuador = null`,
`status=desconhecido_null_honesto`; `presente_73=null` nas duas
interfaces. Sem fonte primária (DTS/headers vendor) identificando o
chip nesta lane, inventar part number, barramento (I2C × PMIC × GPIO/
PWM) ou tipo de atuador (ERM × LRA) é fixture negativa e FAIL.
Frequência de ressonância (se LRA), corrente e derating térmico
seguem desconhecidos.

## Limites como quarentena (não datasheet)
Amplitude normalizada máx. `0.5`, duração `1–200 ms`, repetições `1`,
duty-cycle `0.25`: **quarentena de política offline**
(`natureza=quarentena_politica_nao_datasheet`, `provado_73=false`),
não limite do hardware. Serve só para delimitar o que uma futura
janela autorizada poderia considerar; subir teto, chamar de datasheet
ou marcar provado é FAIL. Zero amplitude = off e exige duração 0.

## Entrega
1. `haptics9_contrato.json` — chip null, 2 interfaces desconhecidas
   sem escrita, limites de quarentena, efeito hipotético (3 exemplos
   dentro da quarentena, `provado_73=false`).
2. `haptics9_invariantes.json` — 14 invariantes (zero=off, clamp/teto
   de quarentena, sem repetição infinita, FF upload×playback, LED
   activate×duration, chip antes de escrita, ERM×LRA, ressonância,
   corrente/thermal, suspend cancela, requested×actual, permissão
   evdev/sysfs, waveform RAM×RTP), todas `nao_provado_73`.
3. `haptics9_fronteiras.json` — 6 fronteiras (input FF evdev, LED
   vibrator, PMIC vibra, driver I2C, sincronia áudio-haptics, HAL
   userspace), dono desconhecido, escrita não autorizada;
   chip/amplitude/duração de HW no 7.3 todos `null`.
4. `haptics9_modelo.py` — funções puras sem I/O (validação de efeito,
   clamp; bool/NaN/inf nunca passam por número).
5. `haptics9_check.py` — fail-closed: schema estrito, chave duplicada
   rejeitada, conjuntos exatos, limites travados. rc 0=PASS_NO_GO,
   1=FAIL, 2=erro (erro nunca vira PASS).
6. 33 fixtures negativas (autorizar load/flash/vibrator/sysfs/evdev,
   chip/atuador/barramento inventados, interface presente/escrita,
   tetos acima da quarentena, limite como datasheet/provado, fechar
   gate, remover invariante/fronteira…).

```bash
python3 -B lab/swarm/w9-73-haptics9/haptics9_check.py
python3 -B -m unittest tests/test_swarm_w9_73_haptics9.py -v
```

## Próximos passos (janela autorizada, fora desta lane)
Identificar chip/atuador/barramento em fonte primária, provar qual
interface existe no 7.3 lendo sem escrever, medir corrente/ressonância
— só então alguma invariante sai de `nao_provado_73`, com revisão
independente. Até lá: NO_GO_HAPTICS9_VIBRATOR_HW / NAO-FLASHABLE.
