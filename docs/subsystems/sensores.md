# sensores — rodin MT6899 (Linux 7.3)

Estado: **NAO-FLASHABLE, HW=0.** Leitura de sensor em hardware nao
provada; nada aqui autoriza flash, reboot, escrita em UFS, carga de
firmware do SCP ou envio de IPI. Este doc so conta como celula da
dimensao doc se `scripts/check-rodin-doc-cells.py`, executado no CI,
validar TODAS as referencias abaixo contra a arvore real: arquivo
apagado/renomeado, ancora divergente, flip de defconfig sem atualizar
este doc ou checker fora do CI reprovam o run (fail-closed).

## Topologia real (sem inventar no AP)

Os sensores de movimento/ambiente (LSM6DSVQ accel/gyro, QMC6308
magnetometro, TSL2522 ALS, vivos no vendor 6.6 via sensorhub/hf)
ficam ATRAS do SCP: nao ha no I2C AP-side para eles no DTS vendor
nem reg AP provado para o hf_manager. Por isso o sensorhub e um no
reservado sem reg, `status = "disabled"`, e so ganha descricao real
com o port SCP + tinysys-IPI + hf medido. Inventar no AP, reg ou
canal IIO aqui fingiria uma topologia que nao existe.

## Referencias canonicas validadas pelo checker

- compatible: `mediatek,mt6899-sensorhub`
- defconfig: `# CONFIG_MTK_SCP_MT6899 is not set`
- teste: `tests/test_scp_sensorhub_checker.py`
- driver: `drivers/iio/sensors/rodin-mt6899-sensors.c`
- driver-scp: `drivers/remoteproc/mtk_scp_mt6899.c`
- binding: `Documentation/devicetree/bindings/iio/mediatek,mt6899-sensorhub.yaml`
- dt: `arch/arm64/boot/dts/mediatek/mt6899-scp-sensorhub.dtsi`
- dt-sensores: `arch/arm64/boot/dts/mediatek/mt6899-sensors.dtsi`
- fragmento: `arch/arm64/configs/rodin-73-scp-sensorhub.config`
- checker: `scripts/check-rodin-scp-sensorhub.py`

## O que cada peca e (e o que ela NAO prova)

- Driver IIO: esqueleto fail-closed, probe sempre -ENODEV, compatible
  orfao sem no DTS/binding proprio; compila, nao le sensor nenhum.
- Driver SCP: dados do MT6899 com validacao de forma e recusa
  -ENODEV; sem ioremap, sem escrita em registrador, sem firmware.
- Binding: no reservado sem reg, `status` travado em disabled;
  qualquer propriedade nova exige o port medido, nao edicao aqui.
- DT sensorhub: SCP e sensorhub disabled; DT sensores: apenas nos
  AP adjacentes do vendor (LED aw21024, irtx-pwm), tambem disabled,
  sem os sensores atras do SCP.
- Fragmento/defconfig: SCP, remoteproc, IIO e o esqueleto local
  pinados off espelhados; flip de qualquer um sem atualizar este
  doc e o checker reprova no CI.
- Checker dedicado: guarda o estado disabled e os pins; o teste
  referenciado exercita esse checker com mutantes.

## Gate para sair do parcial

Provider SCP/tinysys-IPI/hf portado e medido, driver ligando de
verdade (probe sem -ENODEV forcado), canais IIO descritos no
binding/DT e leitura provada em hardware com OK explicito do
Deivison. Ate la: disabled, HW=0, NAO-FLASHABLE.
