# Auditoria power-supply/charger/thermal — rodin 7.3 (NAO-FLASHABLE, HW=0)

Base: `orch4-power` e2325e3 (orq4-power-local). Fontes lidas:
`arch/arm64/configs/rodin_defconfig` (1462 linhas, savedefconfig,
786 =y / 532 =m / 114 not-set / 20 valores medidos), 28 fragmentos
`rodin-73-*.config`/`rodin-clocks.config`,
`mt6899-charger-battery.dtsi`, trechos LVTS/SPMI/thermal-zones de
`mt6899.dtsi`, `docs/real/73-defconfig-{full,dropped-audit}.md`.
Checker: `check_power_config.py --audit` = **94 achados** (40
PERIGOSO, 15 MORTO-Y, 11 FALTANTE, gauge morto, HWMON, 25 CONFLITO
fragmento×defconfig). Zero push/merge/edicao de worktree/flash.

## Critico

1. **`CHARGER_BQ25980=y` (defconfig:732) built-in** — driver de
   charge-pump TI, mesma familia do BQ25985 da placa (i2c10 0x6e,
   no `ti,bq25985` disabled). Contradiz o fragmento
   `rodin-73-charger-battery.config` ("no charger actuation driver
   is enabled") e `73-defconfig-full.md:23,78-80`, que o ligou de
   proposito como substituto do vendor BQ25985. Hoje so nao atua
   porque bus+no estao disabled; um flip de DTS acorda atuacao de
   carga sem port/prova. Correcao: `is not set`, guard no checker.
2. **Gauge morto e =y**: `BATTERY_BQ27XXX=y` (:728) **sem**
   `BATTERY_BQ27XXX_I2C` em lugar nenhum do defconfig — core
   built-in que nunca binda `ti,bq28z610`; fragmento pede =m+_I2C=m
   (conflito). Correcao: ambos =m (read-only, descarregavel).
3. **PMICs reais sem simbolo, PMICs errados =y**: placa =
   MT6685 (SPMI USID 9) + MT6368 (SPMI USID 5, regulators) +
   MT6375 (I2C charger/TCPC). Defconfig nao tem nenhum dos tres e
   liga `MFD_MT6360=y MFD_MT6397=y REGULATOR_MT6357/58/59/6360/
   6397=y REGULATOR_MT6315=m KEYBOARD_MTK_PMIC=m RTC_DRV_MT6397=y
   MTK_PMIC_WRAP=y CHARGER_MT6360=m TYPEC_MT6360=m` — todos mortos
   (nenhum no DTS) e armadilha de bind se um no errado aparecer.
   `SPMI=y SPMI_MTK_PMIF=m` sem match `mediatek,mt6899-spmi`.
4. **Thermal fingido**: LVTS `mediatek,mt6899-lvts` disabled e sem
   match upstream; 29 thermal-zones (119000 mC, soc-max critical,
   sem cooling-maps) inertes — **protecao termica nao existe**.
   Mesmo assim: `THERMAL_EMULATION=y` (temperatura falsa via
   debugfs), `THERMAL_GOV_POWER_ALLOCATOR=y`+`POWERCAP/DTPM=y`,
   `CPU_THERMAL/DEVFREQ_THERMAL=y`, `MTK_THERMAL=m` (auxadc MT635x,
   morto), `GENERIC_ADC_THERMAL=m` (sem NTC/ADC), `HWMON=n` com
   `MTK_LVTS_THERMAL=m` (depends a conferir na arvore pinada —
   risco de simbolo caido em silencio no olddefconfig).

## Perigoso =y (residuo GKI/defconfig generico)

- PM: `HIBERNATION=y PM_USERSPACE_AUTOSLEEP=y PM_WAKELOCKS=y
  PM_DEBUG=y PM_ADVANCED_DEBUG=y` sem prova de suspend/resume.
- Type-C: `TYPEC/TCPM/TCPCI/UCSI=y` + muxes =m sem TCPC bindavel
  (TCPC real = MT6375, sem driver); usb.config pede `TYPEC=m`.
- Cpufreq: `CPUFREQ_DT=y ARM_MEDIATEK_CPUFREQ=y ARM_SCPI/SCMI_
  CPUFREQ=y` consomem OPP/regulator inexistentes; fragmento
  opp-cpufreq manda os dois primeiros OFF e pede
  `SCHEDUTIL/PM_OPP/ARM_MEDIATEK_CPUFREQ_HW=m`, ausentes do defconfig.
- Watchdog/poweroff: `MEDIATEK_WATCHDOG=y` ok explicito, mas
  `ARM_SP805/SBSA/DW/SMC_WATCHDOG=y`, `POWER_RESET_GPIO/XGENE/
  SYSCON(+POWEROFF)=y SYSCON_REBOOT_MODE=y` estrangeiros =y sem
  caminho de poweroff provado (MT6685 sem port), no WDT disabled.
- Reguladores estrangeiros =y: AXP20X BD718XX BD9571MWV CROS_EC
  FAN53555 HI6421V530 MAX77620 MAX8973 MP8859 PCA9450 PF8X00
  PFUZE100 PWM QCOM_SPMI RAA215300 RK808 S2MPS11 TPS65219 (+ =m
  DA9211 LP873X MAX20411 QCOM_PM8008/USB_VBUS TPS65132 VCTRL).
- Charger/bateria estrangeiros: `CHARGER_BQ25890=m CHARGER_RK817=m
  BATTERY_SBS=m BATTERY_MAX17042=m`.

## Faltantes (savedefconfig omite default; fragmento/checker cegos)

`POWER_SUPPLY THERMAL PM SUSPEND REGULATOR` nao aparecem no
defconfig (so inferidos por filhos =y); idem `BATTERY_BQ27XXX_I2C
CPU_FREQ_GOV_SCHEDUTIL PM_OPP ARM_MEDIATEK_CPUFREQ_HW
PM_GENERIC_DOMAINS MTK_SCPSYS_PM_DOMAINS` — os dois ultimos so no
fragmento scpsys, ou seja **o defconfig nao tem power-domain
provider mt6899** apesar do DTS scpsys. Fragmento corrigido torna
todos explicitos. Nota: simbolo promptless/select pode cair no
olddefconfig; conferir no `.config` resolvido da maquina de build local, nao so
no fragmento (mesma regra do `MEDIATEK_WATCHDOG` no cabecalho).

## Conflitos fragmento x defconfig (25, todos os fragmentos)

Power/thermal: charger-battery `BATTERY_BQ27XXX m!=y`; opp-cpufreq
`ARM_MEDIATEK_CPUFREQ/CPUFREQ_DT n!=y`; usb `TYPEC m!=y` (+MTU3/
XHCI/TPHY/XSPHY m!=y, DWC2/3 n!=y); i2c-spi `I2C_MT65XX/SPI_MT65XX
m!=y` (bus do charger/gauge built-in, nao modulo). Fora do escopo
mas medidos: apu/scp `REMOTEPROC n!=y`, scp-sensorhub `IIO n!=y`,
connsys `BT/CFG80211/MAC80211 n!=m`, camera `MEDIA_SUPPORT n!=m`,
pcie `PCI n!=y`, ramoops `PSTORE_* n!=y`, scp-driver `MTK_SCP n!=m`.
Conclusao: fragmentos hoje sao intencao, nao efetivo — merge sem
checker rebaixa/liga em silencio conforme a ordem.

## Correcao entregue (staging)

`rodin-73-power-thermal.config`: cores explicitos, gauge =m+_I2C=m,
zero driver de atuacao de carga/rail/TCPC, thermal honesto
(LVTS =m compile-only, emulation/power-allocator/user-space fora,
step-wise), cpufreq alinhado ao fragmento opp, PMIC/regulator/
typec/watchdog estrangeiros fora, scpsys dentro. Simbolos vendor/
local-only (MT6375/MT6685/MT6368/BQ25985/SC858X,
ARM_MEDIATEK_CPUFREQ_HW) como guard `is not set`/caveat CI, nunca
=y inventado. Aplicacao real = merge_config + olddefconfig +
savedefconfig na maquina de build local + round-trip, fora desta lane.
