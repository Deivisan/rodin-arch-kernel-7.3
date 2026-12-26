# Swarm w1-73-mmc — MMC/SD Linux 7.3, fundacao (offline)

NAO-FLASHABLE. Veredito: `NO_GO_MMC`, `authorizes_flash=false`,
`authorizes_probe=false`, `authorizes_write=false`, `flashable=false`,
`prova_hw=0` em docs, fixtures, checker e testes. Nenhum hardware
tocado, nenhum flash/reboot, nenhuma escrita em UFS/GPT/DL0/particao,
nenhum push nesta lane (staging).

## Contexto
Primeira lane MMC da arvore 7.3 (metodologia-73: matriz gate x
evidencia, checker fail-closed >=12 fixtures, doc, testes; placar
offline separado de HW). O armazenamento interno do rodin e UFS e
esta FORA do escopo MMC — aqui ele aparece so como item
`ufs_fora_de_escopo` desconhecido/intocado, nunca como alvo.
Nada do 6.6 e importado como prova: na 7.3 tudo recomeca `ausente`,
inclusive a existencia de slot SD/eMMC/SDIO, que esta lane nem
afirma nem nega (`existe=null`) sem fonte+DT+log.

## O que esta lane entrega
1. **Matriz gate x evidencia** (`matriz-gate-evidencia.json`): 12 gates
   (identidade do host MSDC, existencia de slot SD, presenca
   eMMC/SDIO, VMMC/VQMMC, clock fonte/teto, bus-width/UHS, pinctrl
   CMD/DAT/CLK, CD/WP GPIO/IRQ, DMA/IRQ/wakeup, tuning SDR104/HS,
   alias/boot/rootfs mmcblk, isolamento UFS/GPT/DL0) x 5 evidencias
   (fonte, dt, log_probe, medicao_hw, revisao_independente) = 60
   celulas, todas `ausente`, nenhuma fecha gate.
2. **Inventario de hosts** (`inventario-hosts.json`): `msdc_sd`,
   `msdc_emmc`, `msdc_sdio`, `ufs_fora_de_escopo` — todos
   `existe=null`, `status=desconhecido`, sem probe/enumeracao provados,
   nenhum permite uso; `estado_atual=desconhecido`.
3. **Parametros desconhecidos** (`parametros-desconhecidos.json`):
   compatible, reg_base, irq, clock fonte/teto, bus_width, modos UHS,
   vmmc/vqmmc, CD/WP GPIO, pinctrl, DMA, tuning — todos `valor=null`,
   `provado=false`, default seguro nao provado. Endereco/IRQ/clock
   sem fonte nao entram; numero inventado reprova no checker.

## Checker e testes
`check_mmc.py` valida os 3 documentos em conjunto, fail-closed:
chaves exatas por doc (campo extra/ausente reprova), bools estritos
(`0`/`"false"` nao passam por `false`, `prova_hw=false` nao e `0`),
cross-checks (parametro null exige gate de identidade; estado
desconhecido exige gate de slot; host desconhecido exige gate de
isolamento UFS) e anti-contrabando em texto livre (`dd`, `mkfs`,
`fastboot`, `/dev/mmcblk`, `root=/dev/mmc` em `notas` reprova).
Saida sempre com `authorizes_flash/probe/write=false` e
`probe_mmc_proven=false`; rc 0=PASS_NO_GO, 1=FAIL, 2=erro.
24 fixtures adversariais em `fixtures/` (autorizar flash/probe/write,
tirar rotulo, inventar prova HW/host/parametro, fechar celula,
remover gate/celula/parametro, contrabando...), todas devem FAIL
com o codigo esperado.

```bash
python3 -B lab/swarm/w1-73-mmc/check_mmc.py
python3 -B -m unittest tests/test_swarm_w1_73_mmc.py -v
```

## Proximos passos (fora desta lane, exigem janela autorizada)
Inventariar fonte/DT MSDC na arvore 7.3 (compatible/reg/irq/clocks/
pinctrl/reguladores), confirmar se ha slot fisico e CD/WP, capturar
log de probe — so entao alguma celula pode sair de `ausente`, com
revisao independente. Habilitar host, enumerar `mmcblk*` ou tocar
boot/rootfs exige lane nova e OK explicito. Ate la: NO_GO_MMC /
NAO-FLASHABLE.
