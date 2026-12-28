# bateria / fuel-gauge + ET7480 — rodin MT6899 (Linux 7.3)

Estado: **NAO-FLASHABLE, HW=0 nesta arvore, sem credito de celula.**
Sem push nesta lane; integracao e do integrador, com prova no CI.

## Diagnostico HW real (.166, leitura)

- Charger quebrado: `can't find et7480 charger`.
- Fuel gauge sem battery `power_supply` (sem psy de bateria).
- No repo 7.3, ET7480 so consta como USB switch
  (`USB_SWITCH_ET7480`, docs/real/73-defconfig-dropped-audit.md).
  Nenhum compatible ET7480 e conhecido — nenhum e inventado aqui,
  e nenhum no ET7480 e criado no DTS.

## Topologia ja no DTS (tudo disabled, sem flip)

`arch/arm64/boot/dts/mediatek/mt6899-charger-battery.dtsi`:
MT6375 @0x34/i2c5 (`mediatek,mt6375`, filhos
`mediatek,mt6375-chg`/`mediatek,mt6375-gauge`), fuel gauge
`ti,bq28z610` @0x55/i2c10 (upstream bq27xxx, somente leitura;
sem monitored-battery, sem limites de design), charge pumps
`ti,bq25985`/`sc,sc858x-standalone` so reserva de endereco.
Nenhum binding novo: reusa-se o compatible existente
`mediatek,mt6375-gauge`; binding do bq28z610 e o upstream.

## Esqueleto entregue (arquivos novos)

- `drivers/power/supply/rodin-battery-gate.h` — gate puro:
  probe sem ET7480 ou sem psy => `-ENODEV`; sem limites
  validados em HW => `-EOPNOTSUPP`; escrita de corrente,
  tensao e charge-enable => `-EPERM` por construcao (sem flag
  de enable); SOC so diagnostico com sanidade de faixa
  (0–100%) e frescor (≤60 s), `-ERANGE`/`-ENODATA` fora disso.
- `drivers/power/supply/rodin-battery-diag.c` — platform
  driver que chama o gate no probe com o estado medido
  (ET7480/psy/limites = 0) e recusa antes de barramento,
  registro de psy ou escrita.
- `Kconfig.rodin-battery-diag` / `Makefile.rodin-battery-diag`
  — fragmentos no padrao vizinho; simbolo nasce desligado,
  nenhum defconfig o liga.
- `scripts/check-rodin-bateria-et7480.py` + testes RED/GREEN
  com mutantes (`tests/test_rodin_bateria_et7480.py`,
  `tests/host_test_rodin_battery_gate.c`).

## Travas

Zero flash/reboot/UFS/playback, nenhum flip `okay`, nenhuma
escrita de carga, nenhum `set_property`, sem monitored-battery
nem limites inventados. Destravar exige: ET7480 identificado
na fonte primária (compatible real), psy do fuel gauge provado
em HW, limites medidos e OK nomeado do Deivison.
