# Swarm w11-73-ledtrig11 — LED triggers, desenho 7.3 (offline)

NAO-FLASHABLE. Veredito: `NO_GO_LEDTRIG11_HW`,
`authorizes_load/flash/led_write/sysfs_write/trigger_write=false`,
`flashable=false`, `prova_hw=0` em docs, fixtures, checker e testes.
Nenhum hardware tocado, nenhum LED/trigger acionado, nenhuma escrita
sysfs, nenhum flash/push nesta lane (staging).

## Eixo novo vs lanes LED anteriores
Lidas antes: `w1-73-led` (fundação: controller/canais/limites
desconhecidos) e `w8-73-led8` (semântica da escala de brilho). Esta
lane **não repete** inventário nem escala: o eixo é o **desenho dos
LED triggers** — catálogo, ciclo de vida, arbitragem/conflito e gates
que teriam de ser provados antes de qualquer trigger ser ligado a um
canal real do rodin/MT6899 no 7.3.

## Referência 6.6 (contexto, não prova)
Escala observada no 6.6: `6000/16383 ≈ 0,366233 (36,6233%)`, só
referência. Checker recalcula e trava o par, mas `prova_73=false`,
`brightness_73=null`, `max_brightness_73=null`: importar 6000/16383
como brightness/teto do 7.3 é fixture negativa e FAIL. Trigger que
modula brightness (timer/pattern/transient) herda essa incerteza.

## Entrega
1. `ledtrig11_triggers.json` — catálogo de desenho com 14 triggers
   (`none`, `default-on`, `timer`, `heartbeat`, `pattern`,
   `transient`, `panic`, `cpu`, `disk-activity`, `netdev`,
   `rfkill-any`, `charging`, `full`, `gpio`): classe, fonte de evento
   genérica, risco e gate; todos `presenca_73=nao_provada`,
   `canal_73=desconhecido`, `ativa_73=false`, `default_73=false`,
   `pode_dirigir_torch_flash=false`. `trigger_atual_73` e
   `default_trigger_73` são `null`.
2. `ledtrig11_arbitragem.json` — prioridade hipotética
   (panic 100 > charging 80 > full 79 > rfkill-any 70 > transient 60 >
   pattern 55 > timer 50 > heartbeat 40 > netdev 35 >
   disk-activity 30 > cpu 25 > gpio 20 > default-on 10 > none 0),
   exclusões mútuas (charging×full, timer×pattern×transient),
   ciclo de vida `unbound→bound_inactive→active⇄suspended`, com
   `removed` terminal, e regras (um trigger por LED, troca limpa
   estado anterior como desenho não provado, brightness após troca
   `null`, suspend restaura `desconhecido`, torch/flash fora do
   desenho, backlight é fronteira disp).
3. `ledtrig11_gates.json` — 16 gates (presença Kconfig, canal,
   `linux,default-trigger` no DT, escrita sysfs, escala ref 6.6,
   limites timer, tuplas pattern, heartbeat, netdev, energia
   charging/full, exclusão torch/flash, fronteira backlight/disp,
   suspend/resume, panic, remoção/cleanup, multicolor), todos
   `nao_provado_73`/`evidencia=ausente`/`fecha_gate=false`.
4. `ledtrig11_modelo.py` — funções puras sem I/O: razão da referência,
   transição válida, estrutura timer/pattern, arbitragem de desenho
   (sempre `authorizes=false`) e exclusão torch/flash fail-closed;
   `bool` nunca passa por número.
5. `ledtrig11_check.py` — fail-closed: schema estrito, chave JSON
   duplicada rejeitada, conjuntos exatos de triggers/gates/prioridades/
   transições, cross-check da razão. rc 0=PASS_NO_GO, 1=FAIL, 2=erro.
6. 30 fixtures negativas (autorizar load/flash/LED/sysfs/trigger,
   importar escala, trigger ativa/presença/canal/default inventados,
   torch por trigger, fechar gate, prioridade adulterada,
   `removed→active`, campo extra, `prova_hw` bool/string…).

```bash
python3 -B lab/swarm/w11-73-ledtrig11/ledtrig11_check.py
python3 -B -m unittest tests/test_swarm_w11_73_ledtrig11.py -v
```

## Decisões de desenho registradas (não provadas)
- Torch/flash/strobe ficam **fora** de trigger genérico: timeout e
  corrente próprios (w1) não podem ser modulados por timer/pattern.
- Backlight não é trigger desta lane (fronteira disp, w1/w8).
- `charging`/`full` dependem de power_supply provado em outra lane;
  prioridade entre eles é hipótese, não fato do rodin.
- Nenhum default: sem DT/canal provados, `default-on` no boot seria
  acender LED sem corrente conhecida — proibido neste desenho.

## Próximos passos (janela autorizada, fora desta lane)
Inventariar `CONFIG_LEDS_TRIGGER_*` e DT no 7.3, identificar canal,
ler trigger atual sem escrever, provar cleanup/suspend — só então
algum gate sai de `nao_provado_73`, com revisão independente.
Até lá: NO_GO_LEDTRIG11_HW / NAO-FLASHABLE.
