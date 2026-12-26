# Swarm w1-73-led — LED Linux 7.3, fundação (offline)

NAO-FLASHABLE. Veredito: `NO_GO_LED_HW`, `authorizes_load=false`,
`authorizes_flash=false`, `authorizes_led_write=false`,
`flashable=false`, `prova_hw=0` em docs, fixtures, checker e testes.
Nenhum hardware tocado, nenhum LED aceso, nenhum flash, nenhuma
escrita em UFS/partição, nenhum push nesta lane (staging).

## Contexto
Primeira lane LED da árvore 7.3 (metodologia-73: matriz
gate×evidência, checker fail-closed ≥12 fixtures, doc, testes;
placar offline separado de HW). Busca na árvore 7.3 local
(`docs/`, `lab/`, `tests/`) não retornou evidência LED/backlight/
torch — portanto nenhum controller (PMIC ISINK, AW/KTD/LM/etc.),
compatible, canal ou corrente é afirmado: tudo recomeça
`ausente`/`desconhecido`, sem importar prova do 6.6.
Backlight é fronteira da lane disp (`backlight_fronteira_disp`),
não propriedade desta lane.

## O que esta lane entrega
1. **Matriz gate×evidência** (`matriz-gate-evidencia.json`): 12 gates
   (controller desconhecido, DT ausente, mapeamento de canal,
   max-brightness/corrente sem fonte, torch/flash strobe timeout,
   thermal derating, trigger/default-on, suspend/wakeup,
   supply/regulator/pinctrl, PWM vs ISINK, permissão sysfs/userspace,
   prova HW ausente) × 5 evidências (fonte, dt, log_boot, medicao_hw,
   revisao_independente) = 60 células, todas `ausente`, nenhuma
   fecha gate.
2. **Canais** (`canais.json`): 8 canais hipotéticos (notificação,
   indicador de carga, torch, flash strobe, RGB×3, fronteira
   backlight/disp), nenhum com presença confirmada, nenhum
   autorizado a acender, `brightness_atual=null`,
   `canal_atual=desconhecido`. Existência não é afirmada.
3. **Limites desconhecidos** (`limites-desconhecidos.json`): corrente
   por canal/torch/flash, timeout de strobe, max_brightness,
   frequência/duty PWM, temperatura de derating, tensão de supply,
   rampa/fade — todos `valor=null`, `provado=false`, default seguro
   não provado. Número sem fonte/medição não entra — em especial
   corrente de torch/flash e timeout de strobe, que são os limites
   que protegem LED e bateria.

## Checker e testes
`check_led.py` valida os 3 documentos em conjunto, com schema
estrito (chaves exatas, chave JSON duplicada rejeitada, `bool` não
passa por `prova_hw=0`) e cross-checks (canal desconhecido exige
gate de mapeamento; limite `null` exige gate de corrente; canal
torch/flash exige gate de strobe). Saída sempre com
`authorizes_load/flash/led_write=false`; rc 0=PASS_NO_GO, 1=FAIL,
2=erro. 20 fixtures adversariais em `fixtures/` (autorizar
load/flash/escrita LED, tirar rótulo, inventar prova HW/canal/
brightness/limite, fechar célula, remover gate/canal, campo extra,
`prova_hw=false`…), todas devem FAIL com o código esperado.

```bash
python3 -B lab/swarm/w1-73-led/check_led.py
python3 -B -m unittest tests/test_swarm_w1_73_led.py -v
```

## Próximos passos (fora desta lane, exigem janela autorizada)
Inventariar fonte/DT LED na árvore 7.3 (controller, compatible,
canais, supply), capturar log de boot/probe, medir corrente e
temperatura de torch/flash com timeout provado — só então alguma
célula pode sair de `ausente`, com revisão independente. Até lá:
NO_GO_LED_HW / NAO-FLASHABLE.
