# Swarm w1-73-battery — bateria/fuel-gauge Linux 7.3, fundacao (offline)

NAO-FLASHABLE. Veredito: `NO_GO_BATTERY`, `authorizes_load=false`,
`authorizes_flash=false`, `flashable=false`, `prova_hw=0` em docs,
fixtures, checker e testes. Nenhum hardware tocado, nenhum flash,
nenhuma escrita em UFS/particao, nenhum push nesta lane (staging).

## Contexto
Primeira lane battery da arvore 7.3 (metodologia-73: matriz
gate x evidencia, checker fail-closed >=12 fixtures, doc, testes;
placar offline separado de HW). Complementa `w1-73-charger` sem
duplica-la: charger cobre TCPC/PD/AICR/ICHG; battery cobre o lado
celula — fuel gauge, SOC/SOH, perfil da celula, NTC/JEITA, impedancia,
limiar de shutdown, ABI `power_supply`, protecao BMS e dreno em
suspend/off-mode. Herda do 6.6 apenas bloqueios como hipotese a
re-provar na 7.3 (ex.: gate FUEL_GAUGE_SOC_SEM_PROVA do charger);
nenhuma prova de HW do 6.6 e importada: na 7.3 tudo recomeca `ausente`.
SOC nao calibrado nao sustenta shutdown nem terminacao/EOC do charger
— acoplamento registrado como gate proprio, nao como prova cruzada.

## O que esta lane entrega
1. **Matriz gate x evidencia** (`matriz-gate-evidencia.json`): 12 gates
   (FG IC/DT battery desconhecidos, perfil da celula, calibracao SOC,
   SOH/ciclos, NTC/JEITA, impedancia/IR, shutdown VBAT, ABI
   power_supply, protecao BMS, dreno suspend/off-mode, acoplamento
   charger<->FG) x 5 evidencias (fonte, dt, log_fg, medicao_hw,
   revisao_independente) = 60 celulas, todas `ausente`, nenhuma fecha
   gate.
2. **Sinais da bateria** (`sinais-bateria.json`): 12 sinais (VBAT, IBAT,
   SOC, SOH, temp NTC, ciclos, capacidade full/design, OCV, impedancia,
   tempo restante, status power_supply), todos `valor=null`,
   nenhum observado em HW, nenhum `confiavel`;
   `sinal_atual=desconhecido`. Percentual de SOC sem log nao entra.
3. **Limiares desconhecidos** (`limiares-desconhecidos.json`): VBAT
   min/shutdown e max, SOC critico, temp min/max de carga e de
   shutdown, IBAT max de descarga, SOH minimo, resistencia maxima,
   histerese — todos `valor=null`, `provado=false`, default seguro
   nao provado. Numero sem fonte/medicao nao entra.

## Checker e testes
`check_battery.py` valida os 3 documentos em conjunto (cross: sinal
desconhecido exige SOC_SEM_CALIBRACAO; limiar desconhecido exige
SHUTDOWN_VBAT_SEM_LIMIAR; sinal atual desconhecido exige
CHARGER_FG_ACOPLAMENTO_SEM_PROVA). Saida sempre com
`authorizes_load=false` e `authorizes_flash=false`;
rc 0=PASS_NO_GO, 1=FAIL, 2=erro.
18 fixtures adversariais em `fixtures/` (autorizar load/flash, tirar
rotulo NAO-FLASHABLE, inventar prova HW/SOC/limiar, sinal confiavel
sem prova, fechar celula, remover gate/celula/sinal...), todas devem
FAIL com o codigo esperado.

```bash
python3 -B lab/swarm/w1-73-battery/check_battery.py
python3 -B -m unittest tests/test_swarm_w1_73_battery.py -v
```

## Proximos passos (fora desta lane, exigem janela autorizada)
Inventariar fonte/DT fuel-gauge+battery na arvore 7.3, capturar log
FG/power_supply, medir VBAT/IBAT/NTC e dreno em suspend — so entao
alguma celula pode sair de `ausente`, com revisao independente.
Ate la: NO_GO_BATTERY / NAO-FLASHABLE.
