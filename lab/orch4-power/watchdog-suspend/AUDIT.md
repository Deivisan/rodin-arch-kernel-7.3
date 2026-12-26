# Auditoria watchdog/RTC/suspend — orch4-power e2325e3 (NAO-FLASHABLE, HW=0)

Veredito: **NO_GO** para armar/pet watchdog, escrever RTC, rtcwake, suspend,
hibernate. Nada executado em HW. PASS do checker = contrato íntegro e ainda
fechado, nunca autorização.

## Achados reais (fonte: orch4-power, leitura direta)

1. **DT é a única trava do watchdog — driver já está compilado.**
   Nó `watchdog@1c00b000` (`mediatek,mt6899-wdt`+fallback `mt6589-wdt`+
   `syscon`+`simple-mfd`, reg `0x1c00b000/0x100`) disabled em
   `mt6899.dtsi:536-543` e de novo `&watchdog` em `mt6899-rodin.dts:294-296`.
   Mas `rodin_defconfig:11 CONFIG_MEDIATEK_WATCHDOG=y` e `:748 CONFIG_WATCHDOG=y`
   (mais SP805/SBSA/DW/SMC/Xilinx, herança defconfig genérico). Um único flip
   de status liga probe via fallback mt6589 sem binding mt6899 provado.
   Checker reprova flip, timeout-sec e drift de config (drift = reauditar,
   mesmo drift "mais seguro" como desligar o config).
2. **Watchdog sem contrato de tempo/pet.** Sem `timeout-sec`, `nowayout`,
   `clocks`, `interrupts`, reboot-mode (omitido de propósito, dtsi:521-535).
   Handoff do bootloader (armado? timeout?) desconhecido: se o LK deixar o
   WDT armado, kernel 7.3 sem pet path provado = reset sem aviso. Gate aberto
   nº1; não inferir do vendor (vendor nem declara status — habilita implícito).
3. **Cadeia RTC inteira disabled em 2 camadas, wake impossível por desenho.**
   `spmi@1cc04000` → `mt6685@9` (`mediatek,mt6685`) → `mt6685_rtc`
   (`mediatek,mt6685-rtc`, base `0x580`, IRQ `<9 0>` IRQ_TYPE_NONE) disabled
   no dtsi:583-626 e overrides board `mt6899-rodin.dts:305-315`. Sem
   `wakeup-source`, interrupts-extended do SPMI omitidos (pio não descrito),
   sem driver SPMI/MFD/RTC 7.3. Logo: sem set_time/alarm/wakealarm/ext_32k e
   **sem fonte de wake RTC para suspend** — rtcwake não tem caminho.
4. **Mismatch RTC no defconfig.** `CONFIG_RTC_CLASS=y` +
   `CONFIG_RTC_DRV_MT6397=y` (defconfig:1120,1144) — MT6397 ≠ MT6685 e não há
   nó mt6397 no DT. Driver errado compilado não prova RTC; risco é alguém
   "fechar o gate RTC" citando o config. `CONFIG_SPMI=y` +
   `CONFIG_SPMI_MTK_PMIF=m` (:691-692): módulo PMIF existe, nó disabled segura.
5. **Suspend: capacidade compilada, prova zero.** `CONFIG_HIBERNATION=y`,
   `PM_USERSPACE_AUTOSLEEP=y`, `PM_WAKELOCKS=y`, `PM_DEBUG/ADVANCED_DEBUG=y`
   (defconfig:88-94). Ausência de `CONFIG_PM_SLEEP` etc. no arquivo **não**
   prova desligado — é savedefconfig, default omitido. Sem nó SPM/driver,
   sem inventário wakeup RO, sem latência/consumo medidos: s2idle plausível
   por desenho, deep não alegável (docs/swarm/w1-73-suspend.md, w1-73-rtc.md).
6. **Colisão de nome s2idle.** `idle-states/s2idle` (dtsi:245-252, PSCI param
   `0x020180ff`) é cpu-idle referenciado pelas 8 CPUs, **não** suspend-to-idle.
   `min-residency-us=<4294967295>` (UINT_MAX) o torna praticamente
   inselecionável por menu/TEO — guarda intencional ou herança vendor, não
   medido. Checker trava param+residency+8 refs; baixar residency reprova.
   Idem `system-vcore`/`mcusysoff_*`: params PSCI vendor sem prova 7.3.
7. **Superfície okay mínima e verificável.** Comentários à parte, o único
   `status="okay"` em todo `arch/arm64/boot/dts/mediatek/` é `&uart0`
   (rodin.dts:148-150). Grep ingênuo acha um segundo "okay" no comentário
   dtsi:560 (vendor RTC) — checker remove comentários antes de escanear.
   Includes finais do board (rodin.dts:465-468, pós-overrides) só trazem
   nós disabled hoje; checker escaneia o diretório inteiro, então fragmento
   futuro com okay/wakeup-source/timeout-sec reprova.
8. **Ruído de consolidação.** Cabeçalho rodin.dts:11-23 tem frases duplicadas
   de merges locais ("OF_EARLYCON_DECLARE)..." ×3). Não funcional, mas
   enfraquece leitura do contrato — limpar numa lane de DT, não aqui
   (sem editar worktree nesta lane).

## Gates abertos (ordem)
wdt handoff/timeout/nowayout/pet → binding clocks/IRQ → drivers SPMI/MT6685
MFD/RTC → cadeia IRQ wake RTC → SPM/deep → inventário wakeup RO → auditoria
resume de drivers → OK explícito Deivison. Cada um exige fonte+DT+log+
medição HW+revisão; QEMU/Android downstream não fecha gate.

## Provas offline
`check_watchdog_suspend.py` rc0 na árvore real; `test_watchdog_suspend.py`
17/17 (1 pristine PASS + 16 mutações FAIL: okay wdt/rtc/spmi/uart1,
timeout-sec, wakeup-source, base/IRQ/reg, residency, LOCALVERSION, drift
config, contrato arm/rtcwake-string/deep-proven/hw=1). Checker nunca abre
/dev/watchdog, /dev/rtc, /sys/power; só lê DTS/defconfig/contract.
