# Swarm w1-73-charger — charger Linux 7.3, fundacao (offline)

NAO-FLASHABLE. Veredito: `NO_GO_LOAD`, `authorizes_load=false`,
`authorizes_flash=false`, `flashable=false`, `prova_hw=0` em docs,
fixtures, checker e testes. Nenhum hardware tocado, nenhum flash,
nenhuma escrita em UFS/particao, nenhum push nesta lane (staging).

## Contexto
Primeira lane charger da arvore 7.3 (metodologia-73: matriz
gate x evidencia, checker fail-closed >=12 fixtures, doc, testes;
placar offline separado de HW). Herda do 6.6 apenas os bloqueios ja
conhecidos como hipotese a re-provar na 7.3 — TCPC sem DT virando DRP,
PD sem contrato, AICR vs ICHG, bool ausente apagando default,
init-setting desligando ILIM/WDT — sem importar prova de HW do 6.6:
na 7.3 tudo recomeca `ausente`.

## O que esta lane entrega
1. **Matriz gate x evidencia** (`matriz-gate-evidencia.json`): 12 gates
   (charger IC/DT desconhecidos, TCPC/DRP, PD, AICR/ICHG, bool/default,
   ILIM/WDT, JEITA/NTC, fuel gauge/SOC, VBUS OVP/OCP, PPS/EPR/e-marker,
   off-mode/suspend) x 5 evidencias (fonte, dt, log_pd, medicao_hw,
   revisao_independente) = 60 celulas, todas `ausente`, nenhuma fecha
   gate.
2. **Estados de carga** (`estados-carga.json`): 12 estados (sem cabo,
   sink default/1.5A/3.0A, PD fixo/PPS, precharge, CC/CV, terminacao,
   thermal throttle, fault latch, off-mode), nenhum observado em HW,
   nenhum permite carga; `estado_atual=desconhecido`.
3. **Limites desconhecidos** (`limites-desconhecidos.json`): AICR, ICHG,
   VCHG, IEOC, VBUS OVP, IBUS OCP, JEITA, WDT, ILIM, VCONN OCP — todos
   `valor=null`, `provado=false`, default seguro nao provado. Numero
   sem fonte/medicao nao entra.

## Checker e testes
`check_charger.py` valida os 3 documentos em conjunto (cross: limite
desconhecido exige gate AICR_MAIOR_QUE_ICHG; estado desconhecido exige
PD_SEM_CONTRATO_PROVADO). Saida sempre com `authorizes_load=false` e
`authorizes_flash=false`; rc 0=PASS_NO_GO, 1=FAIL, 2=erro.
16 fixtures adversariais em `fixtures/` (autorizar load/flash, tirar
rotulo NAO-FLASHABLE, inventar prova HW/limite/estado, fechar celula,
remover gate/celula...), todas devem FAIL com o codigo esperado.

```bash
python3 -B lab/swarm/w1-73-charger/check_charger.py
python3 -B -m unittest tests/test_swarm_w1_73_charger.py -v
```

## Proximos passos (fora desta lane, exigem janela autorizada)
Inventariar fonte/DT charger+TCPC na arvore 7.3, capturar log PD,
medir VBUS/IBUS/VBAT — so entao alguma celula pode sair de `ausente`,
com revisao independente. Ate la: NO_GO_LOAD / NAO-FLASHABLE.
