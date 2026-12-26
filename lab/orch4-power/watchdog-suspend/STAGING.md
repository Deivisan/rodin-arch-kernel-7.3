# STAGING watchdog-suspend (orch4, NAO-FLASHABLE, HW=0)

Base auditada: `~/workspace/kernel/orch73/orch4-power` @ `e2325e3`
(orq4-power-local), worktree não editada (`git status` limpo), sem
push/merge/flash/reboot/UFS/DL0/suspend/rtcwake; watchdog nunca armado.

## Arquivos (sha256; STAGING.md fora da própria lista)
- `AUDIT.md` — e9fdf81941612a698d03a3525c199bbaef8bd4e5428efb07564228f2b6d50abd
- `contract.json` — befdc38589313b7e4e247323e71189c74a1ad1d96a2a6bd20d5987283582df2f
- `check_watchdog_suspend.py` — 84acafd3204256be7f1420393f5e09882afd329b964bceeb8f3943a8b1d2ae55
- `test_watchdog_suspend.py` — e2a9d2c9f15ce8228c0fcd4ca99f8f263f165b72cfdf211e7c7bdd48f87ca86f

## Provas (timeout 60)
```
$ python3 check_watchdog_suspend.py   # rc0
PASS watchdog-suspend: NO_GO mantido (wdt/rtc disabled 2 camadas,
uart0 unico okay, suspend nao provado, HW=0, nada armado)
$ python3 test_watchdog_suspend.py    # rc0, 17/17
```
Checker lê só DTS/defconfig/contract da árvore real: nós únicos disabled
em 2 camadas (watchdog/spmi/mt6685_mfd/mt6685_rtc), identidade/reg/base/IRQ
exatos, sem timeout-sec/nowayout/wakeup-source, único okay = uart0
(comentários removidos), s2idle cpu-idle param/residency/8 refs, defconfig
arriscado registrado sem autorizar, contrato authorizes_*=false/hw=0.
Mutações em cópia tmp (16) todas rc1. Nunca abre /dev/watchdog, /dev/rtc,
/sys/power.

## Veredito
NO_GO armar/pet WDT, escrever RTC, rtcwake, suspend, hibernate. Achado
central: DT disabled é a única trava — `CONFIG_MEDIATEK_WATCHDOG=y`,
`RTC_DRV_MT6397=y` (≠MT6685), `HIBERNATION/PM_USERSPACE_AUTOSLEEP=y` já
compilados. Detalhe e gates em AUDIT.md.
