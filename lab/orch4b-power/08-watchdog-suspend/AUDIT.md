# Auditoria + correção watchdog/RTC/suspend — lane 08 (orch4 4/5, 7.3, HW=0)

Base: `orch4-power2` @ `cce2bc1` (só leitura, `git status` limpo ao fim).
Veredito: **NO_GO** armar/pet WDT, escrever RTC, rtcwake, suspend,
hibernate, autosleep. PASS do checker = contrato fechado, nunca autorização.
Sem push/branch remota/merge/flash/reboot/UFS/DL0/rtcwake nesta lane.

## Divergências medidas na base (checker --audit, rc0)

1. **DT disabled era a única trava do watchdog.** `watchdog@1c00b000`
   (`mediatek,mt6899-wdt`+fallback `mt6589-wdt`+`syscon`+`simple-mfd`,
   reg `0x1c00b000/0x100`) disabled em `mt6899.dtsi` e `&watchdog` no
   board, mas `CONFIG_MEDIATEK_WATCHDOG=y` (defconfig:11, explícito
   "CI/teste exigem"), `WATCHDOG=y` + SP805/SBSA/DW/SMC `=y`, Xilinx `=m`.
   Um flip de status ligava probe via fallback sem binding mt6899 provado,
   sem clocks/IRQ/timeout-sec/nowayout e com handoff do bootloader
   desconhecido (armado? timeout? pet path? — tudo null no contrato).
2. **RTC: cadeia disabled, driver errado compilado.** SPMI→`mt6685@9`→
   `mt6685_rtc` (base `0x580`, IRQ `<9 0>`) disabled nas 2 camadas, sem
   `wakeup-source` em todo `dts/mediatek/` e único `status="okay"` do
   board = `&uart0` (rodin.dts:149; o outro "okay" é comentário).
   Mas `RTC_CLASS=y`, `RTC_DRV_MT6397=y` (MT6397 ≠ MT6685, sem nó),
   `MFD_MT6397=y`, `SPMI_MTK_PMIF=m` e 23 `RTC_DRV_*` estrangeiros.
   Wake RTC inventado a partir disso seria falso: sem driver SPMI/MFD/RTC
   7.3, sem cadeia IRQ de wake, rtcwake não tem caminho.
3. **Filhos do RTC implicit-enabled.** `fg-init@0`, `fg-soc@1`,
   `ext-32k@2` dentro de `mt6685_rtc` não tinham `status` — um flip do
   pai os expunha por acidente.
4. **Suspend compilado sem prova.** `HIBERNATION=y`,
   `PM_USERSPACE_AUTOSLEEP=y`, `PM_WAKELOCKS=y` (+LIMIT/GC),
   `PM_DEBUG/ADVANCED_DEBUG=y`; `SUSPEND`/`PM_SLEEP` ausentes do
   savedefconfig = default omitido, **não** prova de desligado.
   Sem SPM/driver, sem inventário wakeup, sem resume medido.
   `idle-states/s2idle` é cpu-idle (PSCI `0x020180ff`), não
   suspend-to-idle; `min-residency-us=<4294967295>` o mantém
   inselecionável — guarda travada no checker.

## Correção em path-final (diff allowlist verificado pelo checker)

- `arch/arm64/configs/rodin_defconfig`: 40 símbolos `=y/=m` →
  `# ... is not set` (WDT core+drivers, RTC_CLASS+todos `RTC_DRV_*`,
  `MFD_MT6397`, `SPMI_MTK_PMIF`, hibernate/autosleep/wakelocks/PM-debug;
  LIMIT/GC removidos) + guards explícitos `SUSPEND`, `PM_SLEEP`,
  `WATCHDOG_NOWAYOUT`, `WATCHDOG_HANDLE_BOOT_ENABLED`, `RTC_DRV_MT6685`,
  `RTC_HCTOSYS`, `RTC_SYSTOHC`, `MFD_MT6685`. `WQ_WATCHDOG=y` mantido
  (workqueue hung-task ≠ WDT de HW; checker o excetua nominalmente).
  `SPMI=y` core mantido (inerte sem controller/nó). `CPU_IDLE`/
  `ARM_PSCI_CPUIDLE` mantidos (idle ≠ suspend).
- `arch/arm64/boot/dts/mediatek/mt6899.dtsi`: só +3 linhas
  `status="disabled"` (fg_init/fg_soc/ext_32k). Identidade/reg/base/IRQ
  intactos; nenhum timeout/nowayout/wakeup-source inventado.
- `arch/arm64/boot/dts/mediatek/mt6899-rodin.dts`: só overrides
  `&fg_init/&fg_soc/&ext_32k` disabled (3ª camada) + comentário.

## Conflitos/gaps honestos (decisão do orquestrador na integração)

- Lane anterior `orch4-staging/power-config` manteve
  `MEDIATEK_WATCHDOG=y`/`WATCHDOG=y`/`SUSPEND=y`; esta lane, por tarefa
  (fail-closed sem prova), desliga os três. Não mesclar os dois sem decidir.
- `tests/test_73_real_ci_defconfig.py:27` e bundle watchdog9 exigem
  `MEDIATEK_WATCHDOG=y`: integrar exige atualizar teste/CI junto, senão
  CI quebra (esperado, não contornar religando o driver).
- Não é prova de compilação: sem `olddefconfig/savedefconfig` na árvore
  pinada (local build machine) — símbolos promptless (`PM_SLEEP`, guards de
  símbolos inexistentes) podem cair no resolve; conferir `.config`
  resolvido e re-rodar o checker contra ele. `dtc` ausente nesta VM:
  DTB não compilado aqui.
- `MFD_MT6360=y` e demais PMICs errados fora do escopo RTC seguem
  (outra lane). Params PSCI de idle profundo (mcusysoff/system-vcore)
  seguem sem prova 7.3 — não são autorização de suspend.
- Gates p/ qualquer reabertura, em ordem: handoff/timeout/nowayout/pet
  do WDT → binding clocks/IRQ → port SPMI/MT6685 MFD/RTC → cadeia IRQ
  wake → SPM/resume → inventário wakeup RO → medição HW → OK explícito
  do Deivison. QEMU/downstream não fecha gate. HW segue 0.
