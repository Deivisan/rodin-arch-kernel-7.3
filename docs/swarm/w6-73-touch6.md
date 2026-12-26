# w6-73-touch6 — touch Goodix SPI no 7.3: metrologia/desenho experimental (HW=0, NAO-FLASHABLE)

Sexta lane 7.3 do touch, eixo novo: w1 subsistema/quarentena, w2
protocolo/estados, w3 verificação (modelo/fuzz/replay), w4 integração
(binding/probe/locks/PM), w5 ameaças/privacidade/ciclo de vida. Esta wave
não redesenha nenhum deles: desenha **como separar hipóteses rivais sem
executar nada** — desenho experimental pré-registrado, predições
discriminantes, confundidores, controles negativos sintéticos, variável
única, janela/replicação, falsificação, parada de segurança, cegamento de
análise, poder estatístico como parâmetro nulo, análise sequencial,
reprodutibilidade de corpus e cadeia de custódia de evidência. Zero
flash/reboot/UFS/escrita SPI real/raw forçado/IRQ em HW/carregar ou
atualizar fw/reset real/injeção em HW/wake em HW/trace ou coordenada
real/probe/evdev/DT em HW/executar experimento em HW/variar pino ou
variável em HW/medir IRQ em HW; sem push. `executar=false`,
`authorizes=false`, `declares_fix=false`, `hypothesis_only=true`, `hw=0`
em tudo.

## Base (fonte, não chute)

- w45-66-touch17 (6.6): IRQ ~135/s + header SPI zero + GPIO9 low **não
  separa** raw forçado de fw/config ausente; ack errado, reset preso e IC
  sem frame seguem não eliminados, e janela ≥5 s só elimina INT sem pull.
  Na wave6 esse é o problema central: ~135/s é sintoma observado, nunca
  limiar, taxa esperada ou tamanho de efeito assertado — todos nulos.
- w1–w5: chip, compatible, registradores, checksum, gesto-wake, stylus,
  parâmetros elétricos/DT e identidade/assinatura de fw sem fonte. Wave6
  soma a quarentena metrológica: tamanho de amostra, efeito mínimo
  detectável, alfa, poder-alvo, janela de observação, número de
  replicações, limiar de decisão e taxa de IRQ esperada também nulos até
  haver fonte e dados — nenhum número estatístico é inventado aqui.

## Matriz (24 itens, DAG)

4 quarentenas herdadas → herança do sintoma → hipóteses concorrentes →
predições discriminantes → observáveis offline e confundidores →
controles negativos sintéticos e variável única → ordem de intervenção
desenhada (fw/config na ordem do recibo 6.6, só desenho) → janela e
replicação → falsificação e parada de segurança → pré-registro →
cegamento, poder estatístico e análise sequencial → reprodutibilidade e
cadeia de custódia → risco residual → gate de revisão experimental. Cada
item: gate + evidência + `depende_de` + `acoes_permitidas=[]`; sequência
topológica em `lab/swarm/w6-73-touch6/matriz.json`. Obrigatórios: 6
hipóteses rivais (`raw_forcado`, `fw_config_ausente`, `ack_errado`,
`reset_preso`, `ic_sem_frame`, `int_sem_pull`), 12 diagnósticos
(+`predicao_nao_discriminante`, `confundidor_nao_controlado`,
`desvio_pre_registro`, `parada_seguranca_acionada`,
`replicacao_divergente`, `evidencia_sem_custodia`), 14 cenários sintéticos
(header zero … análise cega quebrada), 14 invariantes (+predição antes de
observação, uma variável por vez no desenho, critério de parada
pré-definido, análise cega até o fecho, desvio registrado nunca oculto,
replicação antes de conclusão, conclusão não excede separabilidade) e 8
confundidores nomeados (temperatura, tensão de alimentação, estado de
suspend, versão fw/config, ordem de boot, carga CPU/IRQ, umidade/ESD,
envelhecimento do painel) — nomes apenas, valores nulos.

## Checker fail-closed

`lab/swarm/w6-73-touch6/touch6_check.py <plano.json>` (módulos únicos
`touch6_`, com `touch6_modelo.py`): allowlist de campos (desconhecido
bloqueia, inclusive dentro de item), bloqueia flags ≠ seguras (incl.
`"false"` string), `hw` ≠ 0 inteiro (bool/string bloqueiam), qualquer
autorização de flash/SPI/raw/IRQ-HW/fw-HW/reset/injeção/wake/trace
real/probe/evdev/DT-HW/coordenada real/telemetria/atualização/rollback/
calibração/debugfs-HW/experimento-HW/variar pino ou variável/medir IRQ,
ações agora ou por item, qualquer parâmetro assertado sem fonte (incl.
metrológicos), frame/trace real, não-sintético, pré-registro/predições/
confundidores/cegamento/replicação/custódia não modelados, listas
obrigatórias divergentes ou duplicadas, quarentena violada, item
desconhecido/ausente/duplicado, estado fora de {desenho, quarentena},
gate/evidência vazios, `depende_de` divergente da matriz, sequência
incompleta/duplicada/fora de ordem, IP ou caminho absoluto de home no
plano. Saída sempre com `authorizes=false`; rc≠0 quando bloqueia. Teto:
`DESENHO_COMPLETO_PEDIR_REVISAO_EXECUCAO_PROIBIDA`.
Fixtures: 1 pass + 113 fails de 1 defeito (`run.sh`).

## Próximos gates (fora desta lane, pedem revisão)

1. Fonte do protocolo/DT (datasheet/DT vendor) para chip, registradores,
   checksum, elétricos e identidade/assinatura de fw saírem da quarentena.
2. Revisão humana do pré-registro: predições realmente discriminantes,
   confundidores controláveis e critérios de parada antes de qualquer
   desenho executável; parâmetro estatístico só com fonte e dados.
3. fw/config no rootfs na ordem do recibo 6.6, re-medição do storm
   (~135/s) e qualquer experimento em HW são decisão separada, com OK
   explícito do Deivison — nada aqui autoriza; NAO-FLASHABLE permanece.
