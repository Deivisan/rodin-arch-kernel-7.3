# MT6363 main PMIC — fragmento disabled (rodin MT6899, kernel 7.3)

NAO-FLASHABLE, HW=0. Sem flash/reboot/UFS/DL0, sem enroll, sem
ligar rail algum. Base: `orch4-power2` main `cce2bc1` (somente
leitura).

## Correção de premissa

MT6363 **não é sub-PMIC**: no vendor é `main_pmic: pmic@4`
(SPMI slave 4). Sub-PMIC é o MT6368 (`second-pmic@5`, já na
árvore, disabled); MT6685 é `@9` (clkbuf/rtc, sem regulators).
O que faltava era o PMIC principal inteiro — por isso APU,
fingerprint e UFS/MMC só citavam os rails em comentário.

## Fonte vendor (local build machine, somente leitura, kleaf-166-v2)

`kernel_device_modules-6.6/arch/arm64/boot/dts/mediatek/`:

- `mt6363.dtsi` — 489 linhas, sha256
  `44313212ceb7f54aa38c271f02100c1a67bd2ec8f4d1f768ad5541b6a4dc5f59`
  (conferido remoto e na cópia de leitura). `&spmi { main_pmic:
  pmic@4 { compatible = "mediatek,mt6363"; reg = <0x4
  SPMI_USID>; interrupts = <4>; ... regulators { 39 rails } } }`.
- `mt6899.dts:18339` inclui `mt6363.dtsi` (+ `mt6368.dtsi`);
  `:18343-18399` adiciona `regulator-always-on` a 14 rails
  MT6363; `:18419-18421` deleta `vbuck1/2/4-sshub` (39-3=**36**);
  `:18424-18435` adiciona `pmic-lvsys-notify` sob `&main_pmic`.
- `rodin.dts:1453` só sobrescreve `&mt6363keys` (pinctrl +
  `home2` keycode 115) — nenhum override de rail na board.

## Consumidores bloqueados (vendor, verbatim)

| consumidor | supply | rail |
|---|---|---|
| APU `apu_top_3` (`mt6899.dts:14070-14073`) | `vsram-supply`, `vcore-supply` | `mt6363_vsram_apu`, `mt6363_vbuck2` (`vapu` é `mt6368_vbuck2`, já existe) |
| Fingerprint (`xiaomi_rodin_mt6899_fingerprint.dtsi:15`) | `vufs18-supply` | `mt6363_vufs18` |
| UFS `ufshci` (`mt6899.dts:15806`) | `vcc-supply` | `mt6363_vemc` |
| MMC2 (`cust_mt6899_msdc.dtsi:47`) | `vqmmc-supply` | `mt6363_vio18` |

Na 7.3 esses quatro seguem só em comentário
(`mt6899-apu.dtsi`, `mt6899-fingerprint.dtsi`,
`mt6899-storage.dtsi`). Este fragmento **define os labels**;
ligar qualquer supply é lane separada (driver SPMI+regulator
portado e medido, consumidor ainda disabled, OK do Deivison).

## O fragmento (`mt6899-mt6363.dtsi`, 381 linhas)

`&spmi { mt6363: main-pmic@4 { ... status = "disabled";
regulators { 36 rails } }; };` — label/nome seguem o precedente
`mt6368: second-pmic@5` de `mt6899.dtsi`; `reg = <0x4 0>`
(`SPMI_USID=0`, já registrado lá). Rails verbatim
(compatible/nome/min/max/ramp/modes/allow-set-load), exceto:

- `regulator-always-on` removido de tudo: 11 do `mt6363.dtsi`
  (vs2, vs1, vs3, vemc, vtref18, vaux18, vio18, va15, vio075,
  va12_1, va12_2) + 14 overrides do `mt6899.dts` não copiados.
  Sem `boot-on`. Nada aqui alimenta rail (precedente MT6368).
- `*_sshub` fora (vendor deleta). `isink_load` sem min/max,
  como no vendor — nada inventado.

Omitidos fail-closed (sem driver na 7.3, cada um é lane própria
e nenhum bloqueia os labels): `mtk-spmi-pmic-debug`,
`mt6363-auxadc` (exige `AUXADC_*` de dt-bindings ausente),
`mt6363-efuse`/célula térmica, `mt6363-consys`, `mt6363keys`
(tecla power `wakeup-source`), `mt6363-pinctrl`,
`pmic-lvsys-notify`, `mt6363-temp` térmico.

Integração (quando o integrador aplicar): `#include
"mt6899-mt6363.dtsi"` em `mt6899-rodin.dts` **depois** de
`mt6899.dtsi` (define `&spmi`, disabled), + override redundante
`&mt6363 { status = "disabled"; };` na board, no padrão das
outras lanes. Nenhum supply ligado nesse passo.

## Provas

- Checker `scripts/check-rodin-mt6363-disabled.py` contra
  fragmento + árvore `cce2bc1`: `rails=36/36
  statuses=['disabled'] supplies-wired=0`, rc=0. Exige disabled
  (único status), conjunto exato de 36 rails com min/max
  vendor, zero always-on/boot-on/sshub/wakeup, zero supply
  pendurado ou ligado, `&spmi`/`&mt6368` disabled na árvore.
- Teste `tests/test_check_rodin_mt6363_disabled.py`: **10/10 OK**
  (1 positivo com árvore real; negativos: okay, sem status,
  always-on, reg errado, rail consumidor renomeado, tensão
  drift, supply pendurado, supply ligado; comentário ignorado).
- dtc na maquina de build local (leve, `/tmp`, limpo depois): DTC 1.8.1,
  wrapper mínimo com stub `&spmi` disabled + fragmento →
  rc=0, DTB 5607 B, `fdtget` status=`disabled`,
  compatible=`mediatek,mt6363`, 36 nós em `regulators`.
  Warnings só do stub (unit-address sem reg, interrupt-parent
  ausente — no vendor/árvore o pai é o `&spmi` real, mesmo
  padrão do MT6368). dtc local ausente na VM; prova foi remota.

## Gaps

1. Sem driver SPMI MT6899 nem regulator MT6363 na 7.3: labels
   existem, rails não registram. Flip exige os dois + medição.
2. Supplies APU/FP/UFS/MMC ainda não ligados (de propósito).
3. Filhos não-regulator omitidos (auxadc/efuse/keys/pinctrl/
   consys/debug/lvsys/thermal) — lanes próprias.
4. `interrupts = <4>` sem interrupt-parent explícito, verbatim
   do vendor (idem MT6368); binding upstream a conferir no
   porte do driver.
5. Sem prova em hardware (HW=0, NAO-FLASHABLE).
