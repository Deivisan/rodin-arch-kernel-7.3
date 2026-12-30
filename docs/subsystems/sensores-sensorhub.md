# sensores via SCP/sensorhub — rodin MT6899 (Linux 7.3)

Estado: **NAO-FLASHABLE, HW=0.** Complementa `docs/subsystems/sensores.md`
(celula doc do ledger, que continua generica de proposito: so aponta
compatible/defconfig/teste). Este arquivo descreve o subsistema de
verdade; ele **nao credita celula nenhuma** do placar (85,26% 162/190
segue igual) — markdown nao e prova.

## Topologia real (auditada no DTS vendor)

| Peca | Funcao | Onde vive | No no AP |
|---|---|---|---|
| LSM6DSVQ | acelerometro + giroscopio | atras do SCP | nenhum |
| QMC6308 | magnetometro | atras do SCP | nenhum |
| TSL2522 | ALS (luz ambiente) | atras do SCP | nenhum |

No vendor 6.6 as tres respondem via `sensorhub.ko` + `hf_manager.ko`
(41 tipos hf) sobre tinysys IPI. Nao ha no I2C/SPI delas no DTS do AP
(`arch/arm64/boot/dts/mediatek/mt6899-sensors.dtsi` so descreve o
adjacente: LED AW21024 e irtx-pwm, disabled). Inventar no I2C, `reg`
de hf_manager ou id de tipo hf fingiria uma topologia/contrato que
ninguem mediu; por isso o no e reg-less e fechado:
`mediatek,mt6899-sensorhub`, `status = "disabled"`, binding
`Documentation/devicetree/bindings/iio/mediatek,mt6899-sensorhub.yaml`
(`unevaluatedProperties: false`, so compatible+status). Binding novo
nao cabe nesta lane: o existente ja fecha o no sem inventar
compatible; a frase "no driver binds" dele fica desatualizada com a
camada abaixo e o integrador deve ajusta-la no commit de integracao
(esta lane so entrega arquivos novos).

## Camada entregue (fail-closed, compile-only)

- `drivers/iio/sensors/rodin-sensorhub-gate.h` — gate de canais/tipos
  + parser de amostras, logica pura testavel em host.
- `drivers/iio/sensors/rodin-sensorhub.c` — platform driver no
  compatible existente; o probe confere a forma DT exata do
  binding (no `sensorhub`, compatible unico, `status =
  "disabled"` unico, so compatible+status alem de
  phandle/linux,phandle do DTC, zero filho; desvio e
  estrangeiro) e chama `rodin_sensorhub_gate_probe(enabled,
  foreign, has_scp=false, has_ipi=false, mask)`, retornando o
  veredito. O esqueleto orfao usa o mesmo scan
  (`rodin_dt_shape_scan`, sem nome canonico) e
  `rodin_sensors_probe_decide(enabled, foreign, false, false)`.
- `drivers/iio/sensors/Kconfig.sensorhub` /
  `Makefile.sensorhub` — `CONFIG_RODIN_MT6899_SENSORHUB`, `default n`,
  sem flip em defconfig/fragmento (IIO inteiro segue pinado off).
- O esqueleto orfao `rodin-mt6899-sensors.c`
  (`mediatek,mt6899-rodin-sensors`, sem no nem binding) nao e tocado;
  ele e o registro latente antigo, esta camada e a que casa com o no
  real do DTS.

Semantica do gate (tudo recusa, por desenho):

| Operacao | Tipo/canal invalido | Pedido valido hoje |
|---|---|---|
| probe (forma DT exata + mascara) | `-EINVAL` (forma fora do pin, ou mascara vazia/bit fora de accel/gyro/mag/ALS) | `-ENODEV` mesmo com enabled/scp/ipi verdadeiros |
| `rodin_sensorhub_activate(type, rate_hz)` | `-EINVAL` (tipo desconhecido, rate 0 ou > 1000 Hz) | `-EPERM` |
| `rodin_sensorhub_read(type, out)` | `-EINVAL` (tipo desconhecido ou `out` nulo) | `-EOPNOTSUPP` |

Ativar seria mandar IPI para o SCP ligar a peca; ler sem transporte
nao e amostra zero, e nao-suportado. `RODIN_SENSORHUB_HW_PROVEN` fica
0 e o checker pina esse valor: flipar a constante sem o port medido
reprova o CI.

## Parser de amostras (limites)

Frame binario little-endian montado byte a byte (sem cast
desalinhado): `[type u8][axes u8][reservado u16 = 0][ts_ns s64 LE]
[valor s32 LE x axes]`, 12 bytes de cabecalho, maximo 24 bytes.
Regras duras, todas com teste host:

- `type` tem que ser um dos 4 tipos locais e `axes` tem que casar
  com o tipo (3/3/3/1); comprimento tem que ser exato, nem truncado
  nem com lixo no fim; reservado diferente de zero reprova.
- `ts_ns > 0` e estritamente maior que o da amostra anterior aceita
  (replay/fora de ordem = `-ERANGE`).
- Valores dentro do teto de sanidade (`|v| <= 2^20` accel/gyro/mag,
  `0 <= v <= 2^24` ALS). Isto **nao** e datasheet nem escala: unidade
  real so existe com o contrato hf medido; fora do teto e frame
  corrompido, nao amostra extrema.
- Erro nao escreve nada em `*out` (parse em temporario, commit no
  fim): chamador nunca ve amostra pela metade.

Os tipos sao enum local da camada, **nunca** ids hf: o mapeamento
tipo->id dos 41 tipos hf nao foi auditado e nao pode ser chutado.

## O que destrava (e o que nao destrava)

Destrava, nesta ordem: (1) SCP remoteproc portado e medido
(firmware, load address, watchdog — lane propria, fora daqui);
(2) tinysys-IPI/mailbox com ids medidos; (3) contrato hf
(tipos, escala, rate) lido da fonte vendor e conferido; (4) OK
nomeado do Deivison para trabalho em hardware. So entao
`HW_PROVEN`, status do no e simbolo podem mudar, juntos e com prova.

Nao destrava: compilar o objeto, checker verde, parser testado,
doc detalhado. Nada disso e leitura de sensor em hardware.

## Riscos

- Dois drivers de sensores na arvore (esqueleto orfao + esta camada)
  podem confundir integracao futura; o orfao deve aposentar quando
  esta camada ganhar transporte, nao antes.
- Teto de sanidade do parser pode rejeitar amostra legitima se a
  escala hf real for maior; recalibrar com o contrato medido, nunca
  afrouxar no escuro.
- Se o integrador ligar o simbolo sem wirar o objeto no
  mini-build (cp + OBJECTS + latente), o CI fica verde sem compilar
  a camada: o snippet exato vai no PROVA da lane e o checker cobra
  fragmento/obj-/pin, mas quem integra confere o objeto no log.
