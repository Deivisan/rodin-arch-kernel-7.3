# termica-lvts — rodin MT6899 (Linux 7.3)

## Estado

**NAO-FLASHABLE, HW=0.** O sensor termico LVTS do MT6899 esta
descrito na arvore, mas nao esta armado: o no de device tree esta
`disabled`, o simbolo do driver esta desligado no defconfig e o
unico driver que reivindica o compatible recusa o probe com
`-ENODEV`, sem acesso a registrador e sem registrar zona termica
nem dispositivo de cooling. Nenhuma temperatura e reportada: um
numero sem calibracao alimentando o trip critico descrito seria
pior que nenhum sensor.

Este documento so conta como celula `termica-lvts:doc` se dois
checkers executados no CI validarem as referencias abaixo contra a
arvore real: o compartilhado `scripts/check-rodin-doc-cells.py`
(21 subsistemas, 3 referencias canonicas) e o especifico
`scripts/ci/check-rodin-termica-doc.py` (driver, binding, DT,
defconfig, build compile-only e wiring). Referencia quebrada,
flip de defconfig sem atualizar este doc ou checker fora do CI
reprovam o run. Doc sozinho nao prova nada.

Referencias canonicas (formato exigido pelo doc-cells):

- compatible: `mediatek,mt6899-lvts`
- defconfig: `# CONFIG_MTK_MT6899_LVTS_THERMAL is not set`
- teste: `tests/test_lvts_mt6899.py`

## Device tree

Fonte: `arch/arm64/boot/dts/mediatek/mt6899.dtsi`.

- Um unico no `lvts: thermal-sensor@10315000` com
  `compatible = "mediatek,mt6899-lvts"` e `status = "disabled"`.
- 4 janelas `reg` e 4 `interrupts`, `#thermal-sensor-cells = <1>`.
- 29 thermal-zones, canais `thermal-sensors = <&lvts N>` com
  N de 0 a 28, sem duplicar e sem faltar canal. As 29 zonas
  tambem estao com `status = "disabled"` (terceira trava:
  flip futuro do sensor nao arma zona em silencio), trip
  vendor de 119000 mC com histerese de 2000 mC em todas
  (`soc-max` critical, as outras 28 passive, polling 0):
  trip descrito nao e protecao ativa sem sensor calibrado.
- Zero `cooling-maps` e nenhum dispositivo de cooling descrito:
  nao ha atuador provado para inventar mapa de resfriamento.
- Sem `clocks`, `resets`, `power-domains` ou `nvmem-cells` no no:
  providers e calibracao nao estao descritos, e copia-los do
  vendor sem prova faria o no parecer pronto para probe.

## Driver

Fonte: `drivers/thermal/mt6899-lvts.c` e
`drivers/thermal/mt6899-lvts.h` (mais os headers de gate,
calibracao e conversao no mesmo diretorio).

- Esqueleto fail-closed: existe para o compatible ser reivindicado
  por uma recusa explicita, em vez de cair num modulo vendor ou no
  `lvts_thermal` upstream, que nao tem match para MT6899.
- O probe so inspeciona a existencia de propriedades no DT
  (nunca adquire clock, reset, power-domain ou celula nvmem),
  nomeia no log o que falta e retorna `-ENODEV`.
- Gates em `false`: `hw_validated`, `calibration_described`,
  `providers_described` e `cooling_allowed`. Qualquer um virar
  `true` sem prova de hardware e regressao, nao progresso.
- Constantes: 29 canais (`MT6899_LVTS_NUM_CHANNELS 29U`),
  4 janelas de registrador e 9 celulas de calibracao vendor
  (`lvts_e_data1` a `lvts_e_data9`, so nomes inspecionados).
- Sem mapeamento de registrador, sem leitura/escrita de HW, sem
  IRQ, sem registro de zona termica ou cooling. O teto honesto
  da celula `termica-lvts:driver` e parcial enquanto o simbolo
  estiver desligado e o probe recusar.

## Binding

Fonte:
`Documentation/devicetree/bindings/thermal/mediatek,mt6899-lvts.yaml`.

- `compatible` com `const: mediatek,mt6899-lvts`.
- Allowlist exata de 5 propriedades, todas obrigatorias:
  `compatible`, `reg`, `interrupts`, `#thermal-sensor-cells`
  e `status`. `reg` e `interrupts` com `minItems: 4` e
  `maxItems: 4`; `#thermal-sensor-cells` com `const: 1`.
- `status` obrigatorio e pinado em `const: disabled`: em DT,
  omitir `status` significa `okay`, entao status opcional
  permitiria habilitar o no so apagando uma linha.
- `unevaluatedProperties: false` (exatamente uma vez) e nenhuma
  composicao de schema: propriedade nova de calibracao ou
  provider e mudanca de binding revisada com fonte vendor,
  nunca edicao muda de DTS.

## Defconfig

Fontes: `arch/arm64/configs/rodin_defconfig` e o fragmento
`arch/arm64/configs/rodin-73-lvts.config`; simbolo definido em
`drivers/thermal/Kconfig.mt6899-lvts` (sem `default y/m`) e
objeto em `drivers/thermal/Makefile.mt6899-lvts`
(`obj-$(CONFIG_MTK_MT6899_LVTS_THERMAL) += mt6899-lvts.o`).

Desligados, verbatim, no defconfig (o fragmento LVTS repete
todos menos `CONFIG_MTK_LVTS_THERMAL`, que ele nao toca:
upstream de outros SoCs fica so no defconfig):

- `# CONFIG_MTK_MT6899_LVTS_THERMAL is not set`
- `# CONFIG_MTK_LVTS_THERMAL is not set` (upstream, outros SoCs)
- `# CONFIG_THERMAL_EMULATION is not set`
- `# CONFIG_THERMAL_GOV_USER_SPACE is not set`

Superficies de escrita em userspace ficam desligadas enquanto
nao existe sensor real: emulacao ou governor esquecidos
sobrevivendo a um flip futuro poderiam disparar a zona critica
descrita sem temperatura de verdade.

## Build compile-only

Fonte: `scripts/ci/mini-build.sh`.

- `drivers/thermal/mt6899-lvts.o` esta na lista de objetos
  compile-only do mini-build, com os headers do driver copiados
  no overlay: o `.c` compila no CI mesmo com o simbolo desligado.
- Compilar nao e habilitar: guardas pos-Image reprovam se
  `mt6899_lvts_probe` aparecer no `System.map` ou se existir
  `mt6899-lvts.ko` com o simbolo off.
- O mini-build tambem exige o compatible no DTB decompilado e
  reprova celula de calibracao/efuse vazando para o DTB.

## Checker e testes

- `scripts/check-lvts-mt6899.py`: checker estrutural do
  esqueleto (driver, Kconfig, fragmento, binding, DT e build),
  executado no job de guardas do CI com `--staging .` e o DTSI.
- `scripts/ci/check-rodin-termica-doc.py`: checker desta celula
  doc; valida cada afirmacao numerica e cada caminho citado
  neste documento contra driver, binding, DT, defconfig,
  fragmento, mini-build, serie de patches e wiring de CI.
  Mutante que quebra qualquer referencia reprova.
- `tests/test_lvts_mt6899.py`: teste canonico da celula,
  executado pela lista explicita de `scripts/ci/run-lane-tests.sh`.
- `tests/test_rodin_termica_doc_cells.py`: positivo sobre a
  arvore real mais mutantes em memoria (doc-template, flip de
  defconfig, status okay, canal removido, cooling inventado,
  objeto fora do build, gate ligado, wiring removido).
- Patch da serie:
  `patches/rodin/0063-dt-bindings-thermal-phy-MT6899-LVTS-ranges-and-UFS-m.patch`
  listado em `patches/rodin/series`.

## O que falta para hardware

Nada aqui autoriza flip. Para sair de HW=0 seria preciso, nesta
ordem: fonte vendor da calibracao (`lvts_e_data1` a
`lvts_e_data9`) descrita no binding e no DT como mudanca
revisada; providers (clocks, resets, power-domains) descritos e
provados; mapa de registradores validado; leitura convertida
conferida contra temperatura conhecida; e so entao gates,
`status` e simbolo ligados juntos, com prova em hardware real.
Cooling so entra com atuador descrito e provado.

## Travas

Zero flash, reboot, escrita em UFS ou flip de simbolo/status
sem OK explicito do Deivison. Estado fail-closed tambem e
artefato: desligado e documentado vale mais que ligado e
inventado. NAO-FLASHABLE, HW=0.

## Sem calibracao = sem protecao termica

LVTS sem calibracao provada nao protege nada: nao ha leitura,
nao ha trip valido e nao ha cooling armado. As 29 zonas
descritas (canais 0..28, trip vendor 119000 mC, histerese
2000 mC, polling 0, zero cooling-maps) sao descricao inerte
com o no `disabled`, nao protecao em funcionamento.

- Gate de armamento: `drivers/thermal/mt6899-lvts-arm.h`
  (`mt6899_lvts_arm_gate`): sem calibracao provada retorna
  `-EOPNOTSUPP` e forca `trip_armed=false` /
  `cooling_armed=false`; mesmo com calibracao/HW alegados
  recusa, porque mapa de registradores, layout de
  coeficientes e leitura em HW nao sao provados. Canal
  >= 29 ou histerese negativa: `-EINVAL`. Sem caminho de
  sucesso e sem funcao de avaliar trip (avaliar exige
  temperatura real, que nao existe).
- Probe consulta o gate e continua recusando com `-ENODEV`,
  sem registrar zona termica nem cooling device.
- Conversao saturante pura (`mt6899_lvts_convert_sat_mc`,
  coeficientes sinteticos so em teste host, nenhum provado):
  resultado exato limitado a `[min_mc, max_mc]` do chamador
  com flag `saturated` obrigatoria; raw fora do dominio
  provado e `-ERANGE` com saidas intactas, nunca saturado
  ate parecer plausivel.
- Binding `mediatek,mt6899-lvts`: `unevaluatedProperties:
  false` (forma forte, sem entrada em
  `scripts/ci/dt-binding-exceptions.txt`), `status` fixado
  `disabled`, reg/interrupts fixados nos valores descritos
  e `propertyNames` negando clocks/resets/power-domains/
  nvmem/cooling ate mudanca revisada com fonte vendor.
- Checker: `scripts/check-rodin-lvts-arm-gate.py`; testes:
  `tests/test_73_real_lvts_arm_gate.py` +
  `tests/host_test_lvts_arm.c` (mutantes obrigados a falhar).

Nenhuma celula creditada por esta lane; HW continua 0.
