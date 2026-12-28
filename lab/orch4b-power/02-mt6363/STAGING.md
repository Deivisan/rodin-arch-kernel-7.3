# Lane power 2/8 — MT6363 main PMIC disabled (orch4b, kernel 7.3 rodin)

Base: worktree somente leitura `orch4-power2` main `cce2bc1`
(status limpo antes/depois, não editada). NAO-FLASHABLE, HW=0.
Sem push/branch remota/merge/flash/reboot/UFS/DL0/enroll.

## Achado central

MT6363 não é sub-PMIC: vendor `main_pmic: pmic@4` (SPMI slave
4); sub é o MT6368 `@5` já na árvore. Faltava o PMIC principal
inteiro, então APU (`mt6363_vsram_apu`/`mt6363_vbuck2`),
fingerprint (`mt6363_vufs18`) e UFS/MMC (`mt6363_vemc`/
`mt6363_vio18`) só citavam rails em comentário. Fonte vendor
lida na maquina de build local (kleaf-166-v2, somente leitura):
`mt6363.dtsi` 489 linhas sha256 `44313212ceb7f54a...`,
`mt6899.dts:18339` include, `:18343-18399` 14 always-on,
`:18419-18421` deleta 3 `*_sshub` (39-3=36 rails),
`rodin.dts:1453` só `&mt6363keys`.

## path-final (4 arquivos)

| arquivo | sha256 |
|---|---|
| path-final/arch/arm64/boot/dts/mediatek/mt6899-mt6363.dtsi | 843a04963f534f979d0fd207e6262a9ccd65c744169905f62c03f0076d8c9fe5 |
| path-final/docs/power/mt6363-main-pmic.md | b03b209e0fe705a07891ccff7029768ab1b01b5d4af2a70f8bd617919e33d0a0 |
| path-final/scripts/check-rodin-mt6363-disabled.py | dd73df664be24ae32f60397aad5c7794daed21c8ba65b1e8abc8d50585928fe3 |
| path-final/tests/test_check_rodin_mt6363_disabled.py | 81e9a923ed190e745d6cf39d1b9631621739d42c7fea826c5dbee62d9c9eddac |

Fragmento: `&spmi { mt6363: main-pmic@4 { compatible/reg
<0x4 0>/interrupts <4> verbatim; status = "disabled";
regulators { 36 rails verbatim } }; };`. Always-on removido
(11 do dtsi + 14 overrides não copiados), sem boot-on, sem
sshub, `isink_load` sem min/max como no vendor, nenhum supply
ligado nem referenciado sem label. Filhos auxadc/efuse/keys/
pinctrl/consys/debug/lvsys/thermal omitidos fail-closed.
Integração: include após `mt6899.dtsi` + `&mt6363` disabled
redundante na board; ligar supplies é lane separada.

Checker fail-closed: exige exatamente `status=["disabled"]`,
36 rails exatos com min/max vendor, zero always-on/boot-on/
sshub/wakeup-source, zero supply pendurado/ligado, `&spmi` e
`&mt6368` disabled na árvore, sem duplicar mt6363 no SoC dtsi.

## Provas

- Checker fragmento+árvore `cce2bc1`: rc=0,
  `rails=36/36 statuses=['disabled'] supplies-wired=0`.
- Teste: `RODIN_TREE=orch4-power2 timeout 60 python3
  path-final/tests/test_check_rodin_mt6363_disabled.py -v` →
  **10/10 OK** (positivo árvore real; negativos okay/sem
  status/always-on/reg/rail renomeado/tensão/supply pendurado/
  supply ligado; comentário ignorado).
- dtc local build machine (DTC 1.8.1, `/tmp` limpo depois; VM sem dtc):
  wrapper stub `&spmi` disabled + fragmento → rc=0, DTB
  5607 B, fdtget status=`disabled`, 36 rails. Warnings só do
  stub (unit-address/interrupt-parent; padrão idem MT6368).

## Gaps

Sem driver SPMI/regulator MT6363 na 7.3 (labels não registram
rail); supplies APU/FP/UFS/MMC não ligados de propósito;
filhos não-regulator = lanes próprias; `interrupts=<4>` sem
interrupt-parent explícito (verbatim, conferir no porte);
HW=0, zero prova em hardware.
