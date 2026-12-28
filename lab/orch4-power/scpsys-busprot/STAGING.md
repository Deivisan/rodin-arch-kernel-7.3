# scpsys-busprot — staging orch4 (NAO-FLASHABLE, HW=0)

Blocker mapeado, nao resolvido: bus-protection vendor nao portada.
Nada aqui foi aplicado a worktree, sem push/merge/flash/reboot/UFS/DL0.
Base local: `orch4-power` e2325e3, scpsys/hfrpsys `disabled`,
`mt6899-pm-domains.h` com bp_cfg vazio (comentario L22-26).

## Fontes reais (local build machine, leitura via ssh-tailnet)

| arquivo | sha256 |
|---|---|
| kernel_device_modules-6.6/drivers/soc/mediatek/mtk-scpsys-mt6899.c (822L) | 596fc7df16012a35a58ccfb9c2d0fdd9ae290ba01db782f918d5aafc820b5a66 |
| kernel_device_modules-6.6/drivers/soc/mediatek/scpsys.h (BUS_PROT/_IGN, struct bus_prot) | d3a5b5afef1aaf426c807e79ddafb1c13cec5359cc138767d946b05ebf3eb677 |
| kernel_device_modules-6.6/drivers/soc/mediatek/mtk-scpsys.h (MAX_STEPS=14) | 2bdcad486d813c187250c46139a2bdbb4e0a863f9e9878f4289f7e95a0fe710c |
| kernel_device_modules-6.6/drivers/soc/mediatek/mtk-scpsys.c (semantica set/clr) | 6d174ef4d1020e7720335f85b573f596af700aadb95c3016a240503a0675554a |
| kernel_device_modules-6.6/arch/arm64/boot/dts/mediatek/mt6899.dts (18672L) | 3b94b8823266f2132d74a4f5f4703e0272c8a03448a0fd79e0e0d188e8fe35d2 |
| 7.3 drivers/pmdomain/mediatek/mtk-pm-domains.h | 23c19fe1b9c9af0e983c3ec936a9807aa0d0b2bdba2f35ba84869b512cab6444 |
| 7.3 drivers/pmdomain/mediatek/mtk-pm-domains.c | 85feedfb127ac2336b68567b56424076e76f81aa234a9d039aacb085a8b42f84 |

Vendor rev (source-lock.xml): kernel_device_modules-6.6
0f188d1b8534e50ea53a56e8793881e30fd358ea.

## Mapa (extraido, nao inventado)

- 32 dominios (SPM 7 + HFRP 25), 62 steps bp_table, max 7/dominio
  (adsp-infra, adsp-ao, disp-vcore) = teto upstream
  SPM_MAX_BUS_PROT_DATA=7 exato, sem folga.
- Por tipo: IFR 45, VLP 15, EMI-nemi 1, EMI-semi 1.
- Regmaps (mt6899.dts L1767-1781, L2094-2097; phandles nos dois
  controladores L2008-2011/L2086-2089, todos /0x1000):
  infra-ifrbus-ao 0x1002c000, emi-nemicfg-ao 0x10270000,
  emi-semicfg-ao 0x1030e000, vlpcfg 0x1c00c000.
- Semantica: BUS_PROT(type,set,clr,en,sta,mask), ack_mask=mask;
  BUS_PROT_IGN = ignore_clr_ack=true. So `md` usa BUS_PROT puro
  (3 steps, espera ack no clear); os outros 59 sao _IGN.
  en_ofs so e leitura debug quando set_ofs!=0 (todos !=0 aqui),
  logo cai fora no upstream sem perda funcional conhecida.
- Mapa upstream exato: BUS_PROT->BUS_PROT_WR(block,mask,set,clr,sta),
  BUS_PROT_IGN->BUS_PROT_WR_IGN(...). Blocos INFRA e VLP existem.
- BLOCKER real: EMI nemi/semi (so md, set/clr/en/sta
  0x84/0x88/0x80/0x8c, BIT(6)|BIT(7)) nao tem BUS_PROT_BLOCK_*
  upstream. Port exige enum novo (EMI_NEMI/EMI_SEMI antes de
  BUS_PROT_BLOCK_COUNT) + bus_prot_blocks/access-controllers na
  mesma ordem (probe exige contagem igual, senao -EINVAL).
  Reusar INFRA/SMI seria inventar hardware: proibido aqui.
- Sem bp_table vendor (11): isp-vcore, vde0/1, ven0/1, cam-vcore,
  cam-ccu-ao, dis1-shutdown, mm-infra, dp-tx, csi-rx. HWV nao tem
  protecao nessa tabela; bp_cfg vazio neles e o dado real.
- 36 defines de mascara definidos e NAO usados (cam-vcore,
  mm-infra, dis1, isp-vcore, vde/ven): listados em
  busprot-vendor.json:unused_mask_defines. Nao viram bp_cfg sem
  prova de que o HWV nao faz a protecao por outro caminho.
- Extra: IFR2HFRP ready (infra_ao+0x02c, BIT(28)==0) e VCP ready
  (mminfra_hwv+0x91c) sao o is_vcp_ready vendor, fora do bp_cfg;
  seguem blocker separado p/ flip okay.

## Arquivos

| path | sha256 |
|---|---|
| extract_busprot.py | 218fdc543f969007680b0c347e675ace8eddf3408abd4994b766735b74f76d98 |
| busprot-vendor.json | c4371ab074da4fea6a1e8b312631226cf20005e1a5c7561f0bde9785d626a01c |
| gen_bp_cfg.py | e068399bd4de0a23fec4b1af165cbd8ea109e12a870cf46a9bd3d8ea30010111 |
| bp-cfg-proposal.inc | 41e8793d7602f450a1e5cf5612c83e7d875575c699d8506d6e760f5b9159184d |
| check_busprot_gate.py | 1c5aad259c89f555f79640e540f59f4fbc46f9a84bfe1e8ed034e2f84d8a6eed |
| mt6899-busprot-syscons.dtsi.fragment | 1f6fad08cadb81664d7d0870d94415e82e979ef51967b7b99cdd88ab2fd4a345 |
| tests/test_busprot_gate.py | 96cd36276e1f9801a439caa6e3c03613dd80723085fa63f31f14552472334a1c |

## Provas (timeout 30 busca / 60 teste)

- `extract_busprot.py` sobre copia vendor: `OK domains=32
  bp_steps=62 max_steps=7`; aborta se BUS_PROT raw != parseado,
  mascara sem define, offset fora de 0x1000 ou steps>7.
- `check_busprot_gate.py` no estado atual: PASS disabled,
  bp_entries=0; flip okay (ou status ausente) sem bp_cfg completo
  + blocks + access-controllers + bloco EMI = FAIL rc!=0.
- `timeout 60 python3 tests/test_busprot_gate.py`: ALL PASS
  (8 casos: atual, 2 flips, status ausente, dtsi vazio, mascara
  zero, total adulterado, offset fora da janela).
- Proposta compila com stubs das macros upstream
  (`cc -fsyntax-only`): 60 entries INFRA/VLP; 2 EMI comentadas
  BLOCKER. Nao e prova de kernel nem de HW.
- Sem IP/home/segredo no staging (grep limpo).

## Proximo passo (fora desta lane)

1. Enum BUS_PROT_BLOCK_EMI_NEMI/SEMI + soc_data.bus_prot_blocks
   {INFRA,VLP,EMI_NEMI,EMI_SEMI} (ordem = access-controllers).
2. Colar bp-cfg-proposal.inc por dominio, syscons do fragmento,
   manter disabled; compilar na arvore 7.3 real (local build machine -j12).
3. Gate no CI da lane; flip okay so com prova HW (HW=0 hoje).
