# w1-73-keys — teclas físicas (Linux 7.3, rodin/MT6899)

**NAO-FLASHABLE · HW0 · somente desenho · sem push nesta lane.**

## Desenho
- **power**: proposta `mediatek,pmic-keys` → `KEY_POWER` (dono PMIC a confirmar).
- **volume-up / volume-down**: proposta `gpio-keys` → `KEY_VOLUMEUP`/`KEY_VOLUMEDOWN`.
- GPIOs de volume, polaridade (`active_low`) e `debounce_ms`: **TBD (`null`)** —
  nenhum número inventado; exigem DTS 7.3 + pinctrl/EINT verificados.
- `wakeup-source`: **não alegado** (gate suspend/wakeup separado).

## Gates (todos bloqueados)
`dts-73-keys`, `binding-verificado`, `gpio-pinctrl-eint`, `pmic-keys-dono`,
`polaridade-debounce`, `wakeup-suspend`, `ok-explicito-hw`.

## Checker fail-closed
`lab/swarm/w1-73-keys/checker.py` + `spec.json`: qualquer `*authorizes`/
`*_authorized != false`, gate/célula aprovada, GPIO/polaridade/debounce
inventado, keycode trocado, wakeup alegado, herança 6.6 ou evidência
sintética como prova, ordem/teardown quebrada ⇒ FAIL. `avaliar_tecla` é
descritivo: `authorizes=false` sempre, mesmo com gates descritos.

## Travas
Zero flash/reboot/fastboot/UFS, zero bind/evdev alegado, zero DTS/config
aplicado. Herança 6.6 não é prova 7.3.
