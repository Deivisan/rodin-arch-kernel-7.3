# fingerprint xiaomi_spi_tee — especificação/gate (rodin MT6899, Linux 7.3)

Estado: **NAO-FLASHABLE, HW=0, NO ENROLL.** Nada aqui autoriza
flash/reboot/UFS/enroll/probe. Sensor segue `status = "disabled"`
em `mt6899-fingerprint.dtsi`; este doc fixa o que se sabe do módulo
vendor `xiaomi_spi_tee` como **dado de oráculo** e o gate que impede
blob/módulo entrar na árvore 7.3 sem lane revisada + OK nomeado do
Deivison. Checker: `scripts/check_xiaomi_spi_tee_gate.py`;
teste: `tests/test_check_xiaomi_spi_tee_gate.py`.

## Fatos do oráculo (lidos, nenhum blob copiado/baixado)

| Fato | Valor | Fonte (dado, não base) |
|---|---|---|
| Módulo vendor | `xiaomi_spi_tee.ko` | listagem de árvore Artecxyz/android_device_xiaomi_rodin-kernel (prebuilt RedPanda 6.18, só nome de arquivo lido); modules.load de vários device trees Xiaomi |
| Descrição/alias | "Xiaomi Fingerprint chip TEE driver", alias `xiaomi,xiaomi-fp` | auditoria de hardware do rodin (postmarketos-rodin) |
| Nó DT vendor | `xiaomi-fingerprint@0` sob `&odm`, `spi-max-frequency = <8000000>`, `netlink-event = <29>`, `power-type = <1>` | fragmento vendor já pinado em `mt6899-fingerprint.dtsi` + binding `xiaomi,xiaomi-fp.yaml` |
| Barramento/pinos | spi@11012800 (label spi2) GIC_SPI 754; CLK/CSB/MI/MO = GPIO11/12/13/14; IRQ GPIO8; reset GPIO60 | header de `mt6899-fingerprint.dtsi` (vendor 6.6) |
| Supplies vendor | `vfp`/`vibr` (mt6368), `vufs18` (mt6363) — omitidos no 7.3 | idem, deliberadamente fora até provider+medida |
| Firmware Goodix (nomes) | `goodix_firmware_rodin.bin`, `goodix_cfg_group_rodin.bin` em odm/firmware | auditoria de hardware do rodin |
| Composição (outro SoC) | mt6897: `fp_driver.o fp_netlink.o fp_platform.o`, `obj-m`, `-DCONFIG_FP_MTK_PLATFORM`, includes `drivers/tee/teei/510/...` | zenin1504/kernel_xiaomi_mt6897, Makefile |
| Composição (outro SoC) | dash: `obj-$(CONFIG_XIAOMI_FINGERPRINT) += xiaomi_spi_tee.o`, `xiaomi_spi_tee-y := xiaomi_fp.o` | Content-Creation-Club device-modules dash, Makefile |

Divergência de composição entre oráculos (3 objetos vs 1) prova que
composição **não** é fato pinável p/ rodin: só nome do módulo, alias,
descrição e os valores DT acima são fatos. A fundação 6.18 do
Artecxyz/RedPanda é **NO_GO** em unidade 12 GB (mesma fundação do
omajili-manbu): oráculo de fingerprint/identidade apenas, nunca
base, nunca flash, nunca importar o `.ko`.

## Desconhecido (não inventar)

- Protocolo SPI do sensor, comandos, timing além dos 8 MHz do DT.
- Payload/formato do netlink-event 29 e ABI userspace/HAL.
- TA/UUID no TEE (mitee/teei), canal seguro, formato de template.
- Qualquer ioctl/char device (`/dev/xiaomi-fp` não existe no 7.3).
- Se o sensor físico é Goodix GF de qual modelo (placeholder
  `mediatek,goodix-fp` não carrega modelo).

Preencher qualquer item acima exige fonte primária vendor ou medida
em hardware com OK nomeado — chute reprova no gate de revisão.

## Gate fail-closed (o que o checker impõe)

1. Spec presente com os pins exatos (alias, 8 MHz, netlink 29,
   disabled, NAO-FLASHABLE, NO ENROLL); spec ausente/drift = FAIL.
2. Nenhum blob: `*xiaomi_spi_tee*`, `*goodix*fp*.ko`,
   `goodix_firmware*.bin`, `goodix_cfg*.bin` em qualquer caminho.
3. Nenhuma fonte do módulo vendor: `fp_driver.*`, `fp_netlink.*`,
   `fp_platform.*`, `xiaomi_fp.*` (nomes do oráculo) na árvore.
4. Nenhum token `xiaomi_spi_tee`/`xiaomi-spi-tee` em código, config,
   DTS ou `modules.load*` (allowlist: esta spec, o checker, o teste).
5. `CONFIG_XIAOMI_FINGERPRINT=y|m` e `CONFIG_FP_MTK_PLATFORM`
   proibidos em `arch/arm64/configs/`; referência a
   `drivers/tee/teei/510` em `drivers/input/` proibida.
6. `drivers/` ou `arch/arm64/configs/` ausentes = FAIL (improvável).

Complementa `scripts/check_fingerprint_disabled.py` (DT disabled,
props exatas, skeleton que recusa probe, TEE pinado off), cujo
`DRIVER_RE` passa a cobrir também `xiaomi[_-]spi[_-]tee`,
`fp_(driver|netlink|platform)` e `xiaomi_fp` — antes um
`obj-m := xiaomi_spi_tee.o` passava sem token proibido.

## Ordem de flip (só com OK nomeado do Deivison)

pinctrl/EINT + regulators + clocks spi2 → driver autoral revisado
(sem blob) → canal TEE provado → enroll por último. Cada etapa com
prova executada; placar só sobe com prova no HEAD, nunca com doc.
