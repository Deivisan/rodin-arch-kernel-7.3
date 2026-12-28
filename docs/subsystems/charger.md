# charger — rodin MT6899 (Linux 7.3)

Estado: **NAO-FLASHABLE, HW=0.** Nenhuma atuacao de carga foi provada
em hardware; este doc descreve a arvore real e so conta como celula
charger:doc se `scripts/ci/check-rodin-charger-doc.py` (exercitado por
`tests/test_rodin_charger_doc_cells.py`) validar cada referencia
abaixo contra os arquivos. Referencia quebrada, flip de status ou de
defconfig sem atualizar este doc, ou escrita de hardware nos
esqueletos, reprovam o checker (fail-closed). O checker compartilhado
`scripts/check-rodin-doc-cells.py` continua existindo e nao e
substituido por este. Referencias canonicas dele (formato exato,
validadas tambem pelo checker proprio):

- compatible: `mediatek,mt6375-chg`
- defconfig: `CONFIG_MFD_MT6375_RODIN=m`
- teste: `tests/test_mt6375_rodin_charger.py`

## Gate de seguranca

- sem playback, sem flash, sem escrita em UFS, sem reboot/slot:
  nada neste subsistema autoriza qualquer dessas acoes.
- O no `rodin,charger-onda5-disabled` em
  `arch/arm64/boot/dts/mediatek/mt6899-rodin-charger-onda5.dtsi`
  pina `rodin,charge-enable`, correntes, tensao, PD/PPS/OTG/JEITA,
  `rodin,authorizes-load`, `rodin,authorizes-flash` e
  `rodin,prova-hw` todos em `<0>`, com `status = "disabled"`.
- Habilitar qualquer no exige prova em hardware, revisao de
  seguranca e OK explicito do Deivison. HW=0 ate la.

## Hardware descrito (tudo disabled)

- MT6375 (charger/TCPC I2C) em
  `arch/arm64/boot/dts/mediatek/mt6899-charger-battery.dtsi`:
  pai `mediatek,mt6375`, filhos `mediatek,mt6375-chg` e
  `mediatek,mt6375-gauge`, todos `status = "disabled"`.
  No mesmo fragmento, disabled: fuel gauge `ti,bq28z610`,
  charge pump `ti,bq25985` e `sc,sc858x-standalone`.
- MT6363 (PMIC principal SPMI) em
  `arch/arm64/boot/dts/mediatek/mt6899-mt6363.dtsi`:
  `mediatek,mt6363` com `status = "disabled"` (reguladores e
  auxadc idem); nenhum rail e ligado por este doc.
- Nao existe no DTS para `mediatek,mt6363-charger`: o binding
  `Documentation/devicetree/bindings/power/supply/mediatek,mt6363-charger.yaml`
  registra o contrato antes do no, com `status` const `disabled`
  e `unevaluatedProperties: false`, listado em
  `scripts/ci/dt-binding-expected.txt` sem excecao em
  `scripts/ci/dt-binding-exceptions.txt`.

## Drivers (esqueletos fail-closed)

- `drivers/mfd/mt6363-rodin.c`: MFD SPMI `mediatek,mt6363`,
  probe recusado com `-ENODEV` (gate terminal).
- `drivers/mfd/mt6375-rodin.c`: MFD I2C `mediatek,mt6375` com
  filhos `mediatek,mt6375-chg`/`mediatek,mt6375-gauge`, probe
  recusado com `-ENODEV` antes de qualquer transferencia I2C.
- `drivers/power/supply/mt6363-charger-rodin.c`: charger
  `mediatek,mt6363-charger`, `-ENODEV` sem provider pai
  `mediatek,mt6363` validado; sem escrita regmap/I2C/SPMI, sem
  registro de power_supply e sem set_property.
- `scripts/check-rodin-mt6363-consumers.py` guarda os
  consumidores do MT6363 no mini-build.

## Configuracao (defconfig e fragmentos)

Em `arch/arm64/configs/rodin_defconfig`, verbatim:

- `CONFIG_MFD_MT6375_RODIN=m` (so o esqueleto modular fail-closed)
- `# CONFIG_MFD_MT6363_RODIN is not set`
- `# CONFIG_CHARGER_MT6363_RODIN is not set`
- `# CONFIG_BATTERY_MT6899_CHARGER is not set`
- `# CONFIG_CHARGER_MANAGER is not set`

Fragmentos: `arch/arm64/configs/rodin-73-charger-battery.config`
(fuel gauge upstream + `CONFIG_MFD_MT6375_RODIN=m`, nos disabled) e
`arch/arm64/configs/rodin-73-charger-onda5.config` (nenhum driver
de charger/PD/TCPC ligado).

## Build e testes (prova offline, nao hardware)

- `scripts/ci/mini-build.sh` compila compile-only
  `drivers/mfd/mt6363-rodin.o`, `drivers/mfd/mt6375-rodin.o` e
  `drivers/power/supply/mt6363-charger-rodin.o` (assert de `.o`/`.ko`,
  sem probe e sem link de Image como prova de carga).
- Testes existentes: `tests/test_mt6363_charger_rodin.py` e
  `tests/test_mt6375_rodin_charger.py`.
- Este doc: `scripts/ci/check-rodin-charger-doc.py` +
  `tests/test_rodin_charger_doc_cells.py` (mutantes: remover
  referencia, flip de status e flip de defconfig reprovam).

## O que falta (honesto)

Driver continua parcial (disabled, teto de esqueleto): sem limites
de carga provados, sem JEITA/PD validados, sem leitura de bateria
em hardware e com o charger do aparelho conhecido quebrado no
kernel vendor. Promover qualquer celula alem de doc exige hardware
real com OK nomeado — nao este documento.
