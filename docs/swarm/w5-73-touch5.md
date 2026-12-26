# w5-73-touch5 — touch Goodix SPI no 7.3: ameacas/privacidade/ciclo de vida (HW0, NAO-FLASHABLE)

Quinta lane 7.3 do touch, eixo novo: w1 subsistema/quarentena, w2
protocolo/estados, w3 verificacao (modelo/fuzz/replay), w4 integracao
(binding/probe/locks/PM). Esta wave nao redesenha nenhum deles: desenha
**seguranca e operacao ao longo do tempo** — modelo de ameacas do
pipeline SPI->parser->slots->evdev->userspace, storm IRQ como DoS,
injecao de eventos, proveniencia/assinatura de fw e integridade de
config, atualizacao/rollback e compatibilidade de versoes, privacidade
de coordenadas (dado sensivel: minimizacao, sem log, telemetria so
agregada sem PII), permissoes de debugfs/sysfs, degradacao segura e
orcamento de recuperacao, calibracao de campo e acessibilidade como
desenho, supply-chain, auditoria sem coordenadas, resposta a incidente
e fim de vida/deprecacao. Zero flash/reboot/UFS/escrita SPI real/raw
forcado/IRQ em HW/carregar ou atualizar fw/rollback em HW/reset real/
injecao em HW/wake em HW/trace ou coordenada real/exportar telemetria/
calibrar em HW/habilitar debugfs em HW/probe/evdev/DT em HW; sem push.
`executar=false`, `authorizes=false`, `declares_fix=false`,
`hypothesis_only=true`, `hw=0` em tudo.

## Base (fonte, nao chute)

- w45-66-touch17 (6.6): IRQ ~135/s + header SPI zero + GPIO9 low nao
  separa raw forcado de fw/config ausente; ack errado, reset preso e
  IC sem frame seguem nao eliminados. Na wave5 o storm vira cenario de
  DoS/degradacao e fw/config ausente vira ameaca de integridade — a
  incerteza e modelada, nunca resolvida por afirmacao; ~135/s e sintoma
  observado, nao limiar assertado.
- w1-w4: chip, compatible, registradores, checksum, gesto-wake, stylus
  e parametros eletricos/DT sem fonte. Wave5 soma a quarentena de
  ciclo de vida: nome/versao/esquema de assinatura de fw, versao de
  config, retencao/taxa de telemetria e data de EOL tambem nulos.

## Matriz (24 itens, DAG)

4 quarentenas herdadas -> modelo de ameacas -> superficie SPI/IRQ-DoS e
injecao de eventos -> proveniencia fw -> integridade config ->
atualizacao/rollback -> compatibilidade ABI e calibracao; ameacas ->
privacidade de coordenadas -> telemetria sem PII -> permissoes debug;
DoS+injecao -> degradacao segura -> orcamento de recuperacao e
acessibilidade; supply-chain + auditoria -> resposta a incidente ->
fim de vida -> risco residual -> gate de revisao de seguranca. Cada
item: gate + evidencia + `depende_de` + `acoes_permitidas=[]`;
sequencia topologica em `lab/swarm/w5-73-touch5/matriz.json`.
Obrigatorios: 18 diagnosticos (+`fw_recusado_assinatura`,
`config_adulterada`, `injecao_suspeita`, `storm_dos_contido`,
`telemetria_descartada_privacidade`, `degradacao_ativada`), 20 cenarios
sinteticos (+fw assinatura invalida, frame forjado, storm sustentado,
rollback incompativel, tentativa de log com coordenada, dump debugfs,
wake-spoofing) e 18 invariantes (+sem log de coordenadas, fw sem
proveniencia recusado, storm nao trava o sistema, rollback atomico no
modelo, telemetria sem PII, fail-closed sempre), alem de 10 ameacas
obrigatorias (DoS, injecao, fw/config adulterados, vazamento de
coordenadas/debugfs, wake-spoofing, escalacao via input, rollback para
versao vulneravel, reidentificacao por telemetria).

## Checker fail-closed

`lab/swarm/w5-73-touch5/touch5_check.py <plano.json>` (modulo unico
`touch5_`, com `touch5_modelo.py`): allowlist de campos (desconhecido
bloqueia, inclusive dentro de item — ex. campo de GPIO), bloqueia flags
!= seguras, `hw!=0`, qualquer autorizacao de flash/SPI/raw/IRQ-HW/fw-HW/
reset/injecao/wake/trace real/probe/evdev/DT-HW/coordenada real/
telemetria/atualizacao/rollback/calibracao/debugfs-HW, acoes agora ou
por item, qualquer parametro assertado sem fonte (incl. assinatura/
versoes/telemetria/EOL), frame/trace real, nao-sintetico, ameacas/
privacidade/proveniencia/rollback/degradacao nao modelados, listas
obrigatorias divergentes ou duplicadas, quarentena violada, item
desconhecido/ausente/duplicado, estado fora de {desenho, quarentena},
gate/evidencia vazios, `depende_de` divergente da matriz, sequencia
incompleta/duplicada/fora de ordem. Teto:
`DESENHO_COMPLETO_PEDIR_REVISAO_EXECUCAO_PROIBIDA`.
Fixtures: 1 pass + 84 fails de 1 defeito (`run.sh`).

## Proximos gates (fora desta lane, pedem revisao)

1. Fonte do protocolo/DT (datasheet/DT vendor) p/ chip, registradores,
   checksum, eletricos e identidade/assinatura de fw sairem da quarentena.
2. Revisao humana do modelo de ameacas/privacidade/rollback e da
   politica de telemetria antes de qualquer desenho executavel.
3. fw/config no rootfs na ordem do recibo 6.6, re-medicao de storm e
   qualquer acao em HW sao decisao separada, com OK explicito do
   Deivison — nada aqui autoriza; NAO-FLASHABLE permanece.
