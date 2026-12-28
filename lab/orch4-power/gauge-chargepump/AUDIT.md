# Auditoria gauge BQ28Z610 + charge pumps BQ25985/SC858x — rodin 7.3

NAO-FLASHABLE · HW=0 · authorizes=false · veredito NO_GO_ACTUATION.
Worktree auditada (leitura): orch4-power @ e2325e3. Nada editado nela.
Vendor lido via ssh-tailnet (local build machine, leitura): fonte-interna-nao-publica
@ a4e7c317, docs/power-arch1.md, docs/arch1-gauge.md, lab/rodin_gauge_ro.c.

## Estado 7.3 (medido)
- `mt6899-charger-battery.dtsi`: fuel-gauge@55 `ti,bq28z610` reg 0x55,
  charge-pump@6e `ti,bq25985` reg 0x6e, charge-pump@6f
  `sc,sc858x-standalone` reg 0x6f — todos `status="disabled"`, só
  compatible/reg/status. Sem interrupts/pinctrl/supplies/monitored-battery.
- Buses i2c5 (0x11f01000) e i2c10 (0x11280000) `disabled` em
  mt6899-i2c-spi.dtsi; rodin.dts inclui o fragmento (linha 51).
- Fragmento config: POWER_SUPPLY=y, BATTERY_BQ27XXX=m, _I2C=m. OK isolado.
- Sem drivers/power/ na worktree (overlay DTS/config apenas).

## Achados (FAIL reais, checker rc=1 na árvore atual)
1. **defconfig `CONFIG_CHARGER_BQ25980=y`** (rodin_defconfig:732) contradiz
   o comentário do fragmento ("No MT6375/BQ25985/SC858x charger driver is
   enabled here") no produto mesclado. BQ25980 é driver de família TI;
   sem prova da of_match NÃO vincular `ti,bq25985`, tratar como capaz de
   atuar (fail-closed). Hoje nó+buses disabled = sem probe; um flip de
   status = probe de bomba de carga. Correção proposta (não aplicada):
   `# CONFIG_CHARGER_BQ25980 is not set` no defconfig ou prova de of_match.
2. **defconfig `CONFIG_BATTERY_BQ27XXX=y`** (:728) diverge do fragmento =m;
   resultado depende da ordem de merge.
3. **defconfig sem `CONFIG_BATTERY_BQ27XXX_I2C`**: core built-in sem glue
   I2C até o fragmento mesclar — estado final ambíguo.

## Vendor-verbatim (citações curtas, fonte acima)
- power-arch1.md:68-70: `| Medidor TI BQ28Z610 | bq28z610 | bq28z610.ko |`
  / `| Bomba de carga SC858x | sc,sc858x-standalone | sc858x_charger.ko |`
  / `| Bomba de carga TI BQ25985 | ti,bq25985 | bq25985_charger.ko |`
- power-arch1.md:171-173: "o DT do rodin desabilita algumas proteções do
  SC858x (`bat-ovp-disable`, `bat-ocp-disable`, `tsbat-flt-disable`,
  `tshut-disable`)" — nenhuma dessas props existe no 7.3 (checker proíbe).
- power-arch1.md:175: "`bq28z610.ko`: escreve comandos MAC no medidor
  (fast-charge disable, atualização de limiares de shutdown)".
- arch1-gauge.md:24-26: nó vendor `bq28z610@55` com
  `compatible = "bq28z610"` (sem prefixo ti,), sem disabled, com
  `enable_shutdown_delay`, `max_chg_power_120w`, `slave_connect_gpio`.
  7.3 usa `ti,bq28z610` (upstream) e omite tudo isso — divergência
  intencional e correta; checker reprova voltar ao compatible vendor.
- arch1-gauge.md:119-121: filhos i2c10 vendor `bq28z610@55`,
  `sc858x-charger@6F`, `bq25985@6E` (+ rt6160@75 disabled, ausente no 7.3).
- arch1-gauge.md:81: "não carregar `bq28z610.ko`, não usar MAC".
- rodin_gauge_ro.c:18-20 confirma os 3 endereços/compatibles vendor.
- Config vendor (power-arch1.md): `XMEXT_SC858X_CHG_PUMP=m`,
  `CHARGER_BQ25985=m`, `XMEXT_TI_GAUGE=m` — todos proibidos aqui.

## Contrato fail-closed (staging)
driver-data.json = fonte única (devices/addr/compatibles/allowlist de
props/configs proibidas). checker.py lê DTS+i2c+config+defconfig como
texto: nó exato, reg exato, disabled exato, props == allowlist, props
vendor proibidas em qualquer lugar, nenhum "okay", buses disabled,
fragmento só allowlist, defconfig sem driver atuante. Qualquer
desconhecido/extra/habilitado = FAIL. PASS nunca autoriza enable/probe.
