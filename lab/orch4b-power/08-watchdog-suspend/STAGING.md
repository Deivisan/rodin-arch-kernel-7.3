# STAGING 08-watchdog-suspend (orch4 4/5, kernel 7.3 rodin MT6899, NAO-FLASHABLE HW=0)

Base auditada só leitura: `~/workspace/kernel/orch73/orch4-power2` @
`cce2bc1` (`git status` limpo ao fim, worktree não editada).
Sem push/branch remota/merge/flash/reboot/UFS/DL0/rtcwake; nada armado.

## Arquivos (sha256; STAGING.md fora da própria lista)
- `AUDIT.md` — ca98810ccfbba4d2811a0b58b597c007dc642ff3432d7da70a60e84598684ebb
- `contract.json` — fb7fa40260a3252da6eb5438c32227413e2ee95fd49faa566a8ca95a04c95604
- `check_watchdog_suspend.py` — cffb6db9ffd6522c87ae542c051cf7eca208a3030797e0283388fa006a098aad
- `test_watchdog_suspend.py` — 5dc75e9b94b816c3636cb54faec34bc02608b0048b49d66d596f1cc13fb63fd2
- `path-final/arch/arm64/configs/rodin_defconfig` — e5b0ae7088e81fcc06a21eb519aec24a183daa5b918ef6dd651a50c9148f7c73
- `path-final/arch/arm64/boot/dts/mediatek/mt6899.dtsi` — 6abff7d732bd09fd454cd4d8e850e0239b530630e43aa0b033bbcc1d7353a74a
- `path-final/arch/arm64/boot/dts/mediatek/mt6899-rodin.dts` — f47519b3a33b6d44f54381333449ed2dbe8ad267ed4c95871413d71a2da8ae1d

## Correção (detalhe/gates em AUDIT.md)
Config: 40 símbolos `=y/=m`→not set (WDT core+drivers incl.
`MEDIATEK_WATCHDOG`, `RTC_CLASS`+todos `RTC_DRV_*` incl. MT6397 errado,
`MFD_MT6397`, `SPMI_MTK_PMIF`, hibernate/autosleep/wakelocks/PM-debug)
+ guards explícitos `SUSPEND/PM_SLEEP/WATCHDOG_NOWAYOUT/
HANDLE_BOOT_ENABLED/RTC_DRV_MT6685/HCTOSYS/SYSTOHC/MFD_MT6685`.
DTS: filhos RTC fg_init/fg_soc/ext_32k (implicit-enabled) ganham
`status="disabled"` no dtsi + override no board; WDT/SPMI/MFD/RTC já
disabled nas 2 camadas, identidade/reg/base/IRQ intactos, nenhum
timeout-sec/nowayout/wakeup-source inventado, único okay = uart0.

## Provas (timeout 60)
```
$ python3 -B check_watchdog_suspend.py --audit   # rc0
AUDIT base cce2bc1: 18 simbolos perigosos ligados: MEDIATEK_WATCHDOG=y, ...
AUDIT ausentes no savedefconfig (default omitido != desligado): SUSPEND, PM_SLEEP
$ python3 -B check_watchdog_suspend.py           # rc0
PASS watchdog-rtc-suspend: NO_GO mantido (WDT/RTC/SPMI disabled 2+ camadas,
drivers fora, suspend bloqueado, sem wake inventado, HW=0, nada armado)
$ python3 -B test_watchdog_suspend.py            # rc0, 19/19 em ~10s
```
Negativos todos rc1: flip okay WDT (dtsi+board)/RTC/SPMI, remover
disabled de filho RTC, wakeup-source/timeout-sec/nowayout inventados,
religar MEDIATEK_WATCHDOG/RTC_DRV_MT6397/HIBERNATION/AUTOSLEEP/SUSPEND,
apagar guard SUSPEND, baixar residency s2idle, drift config fora da
allowlist, contrato authorizes/"false"/bool-int/timeout inventado.
Ausente/uso inválido rc2. Checker nunca abre /dev/watchdog, /dev/rtc,
/sys/power; diff vs worktree restrito à allowlist (config aprovada +
linhas DT status-disabled/override/comentário, zero remoção DT).

## Gaps
Sem olddefconfig/dtc nesta VM (prova de compilação = local build machine);
conflito com power-config (mantinha WDT/SUSPEND=y) e com
test_73_real_ci_defconfig/watchdog9 (exigem MEDIATEK_WATCHDOG=y) —
decisão/atualização na integração, nunca religar p/ passar CI.
Veredito NO_GO armar/pet, RTC write/wake, rtcwake, suspend, hibernate.
