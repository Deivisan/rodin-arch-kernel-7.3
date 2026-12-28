# Auditoria dos símbolos vendor caídos do defconfig 7.3 — NAO-FLASHABLE, HW=0

Fonte: `dropped-vendor.txt` (82 linhas) e `dropped.txt` (1051) da lane
defconfig-full na maquina de build local, conferidos contra o `.config` resolvido
7.3.11 e contra a fonte vendor 6.6 (kleaf-166-v2). Correção de
contagem: `CONFIG_NFC=y` consta na lista, mas resolveu como
`CONFIG_NFC=m` — não caiu, só rebaixou. São **81 símbolos realmente
ausentes** + 1 rebaixado. `CONFIG_I2C_CHARDEV=y` sobreviveu.

## Categorias (82 linhas, soma conferida por script)

| categoria | n | destino |
|---|---:|---|
| KSU/SUSFS | 11 | nunca portar (corte deliberado) |
| UFS Xiaomi/FFU | 11 | não portar sem prova; escrita em UFS é trava dura |
| display (painéis O10 DSC, MI_DISP, logger) | 7 | port futuro, bloqueado pelo pipeline 0119–0122 |
| câmera (imgsensor, SGM38121, WL2866D, OCP81377) | 6 | port futuro; regulador de câmera só com prova |
| touch/fingerprint (FT3683G, Goodix BRL, Xiaomi FP) | 7 | lanes próprias; enroll só com OK do Deivison |
| power (BQ25985, SC858X, gauge TI, PD, HL7603) | 5 | port futuro; carga só fail-closed, nunca atuar sem prova |
| áudio/háptico (AW882XX, vibradores, AW haptic) | 4 | AW882XX bloqueado pela trava DL0/FS19xx |
| LED | 2 | **LEDS_AW21024 portado nesta lane**; trigger backlight depois |
| NFC (NXP I2C, P73, clkbuf) + NFC=y→m | 4 | upstream já tem NFC_NXP_NCI_I2C; eSE nunca é alvo |
| MTK_VOW (voice wakeup) | 8 | depende de DSP/SCP não portado |
| MITEE/TEE | 2 | depende de TEE não portado |
| MI/MTK misc (MPBE, hwconf, thermal, debug) | 9 | sem valor upstream; não portar |
| hw misc (ET7480 USB switch, simtray) | 2 | candidatos a port pequeno futuro |
| build/meta (produto, localversion, LSM, rust) | 4 | já resolvidos por corte deliberado no seed |

## Por que AW21024 foi o port desta lane

- É o único da lista com DTS já descrito e `disabled` no 7.3
  (`aw21024_led@30` no i2c11, lane sensors), fonte vendor completa
  (809 linhas) e zero risco de carga/áudio/flash: é um LED RGB I2C.
- Upstream 7.3.11 tem `LEDS_AW2013`/`LEDS_AW200XX`, mas não AW21024;
  o símbolo caía por não existir, não por depends.
- Port limpo em `drivers/leds/leds-aw21024.c`: regmap + led_classdev,
  chip-id `0x18` fail-closed (não binda outro chip em 0x30), valores
  de placa vendor-verbatim (clk_pwm=1, led_current=63, wb=255/255/255),
  reset-gpios opcional via gpiod. Fora de propósito: sysfs `reg`
  (escrita arbitrária de registrador), tabelas de efeito/breath.
- `CONFIG_LEDS_AW21024=m` fica em fragmento
  (`arch/arm64/configs/rodin-73-display-touch.config`), **não** no
  `rodin_defconfig`: o CI é fail-closed contra Kconfig vanilla e o
  símbolo só entra no defconfig quando o driver pousar na árvore
  pinada do CI, pelo processo seed→olddefconfig→savedefconfig.
- Nó DT segue `disabled`: flip só com pinctrl/clocks do i2c11 +
  reset GPIO3 portados e medidos, com OK do Deivison.
- Prova offline na maquina de build local: `leds-aw21024.o` compilado na árvore
  7.3.11 pinada (`ARCH=arm64 LLVM=1 -j4 nice 10`, `CONFIG_LEDS_AW21024=m`
  via Kconfig temporário, árvore restaurada limpa depois), `.o` de
  9.416 bytes, `checkpatch.pl --strict` 0 erros/0 warnings/0 checks,
  unittest estático 6/6 OK.

## Próximos ports ranqueados (desta lista)

1. `USB_SWITCH_ET7480` / `SIMTRAY_STATUS` — pequenos, sem atuação.
2. Painéis O10 DSC — depois do pipeline display 0119–0122.
3. BQ25985/SC858X — só descrição fail-closed, como a lane charger.
Nunca: KSU/SUSFS, UFS FFU/FBO, AW882XX (DL0), enroll de fingerprint.
