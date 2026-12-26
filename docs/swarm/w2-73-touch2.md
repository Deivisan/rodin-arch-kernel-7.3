# w2-73-touch2 — touch Goodix SPI no 7.3: protocolo/estados offline (HW0, NAO-FLASHABLE)

Segunda lane 7.3 do touch, sobre `w1-73-touch` (matriz de subsistema,
quarentena chip/compatible). Esta wave desenha o comportamento:
máquina de estados, parser, slots, ack, storm, recuperação — sem tocar
hardware. Zero flash/reboot/UFS/escrita SPI real/raw forçado/IRQ em HW/
carregar fw/reset real; sem push. `executar=false`, `authorizes=false`,
`declares_fix=false`, `hypothesis_only=true` em tudo.

## Base (fonte, não chute)

- w45-66-touch17 (6.6): IRQ ~135/s + header SPI zero + GPIO9 low não
  separa raw forçado de fw/config ausente; ack errado, reset preso e
  IC sem frame seguem cenários alternativos não eliminados.
- w1-73-touch: modelo do chip e compatible sem fonte no repo 7.3.
  Consequência nesta wave: registradores, algoritmo de checksum,
  gesto-wake e stylus também ficam em **quarentena**; timings,
  resolução e limiar de storm são parâmetros nulos a calibrar, nunca
  números assertados.

## Matriz (15 itens, DAG)

Estados init → fw ordem/rollback → suspend/resume; registradores →
checksum → parser sintético → slots/coordenadas/pressão → palm;
parser+estados → ack/coalescing → backoff/diagnóstico → ESD/reset;
gesto-wake e stylus em quarentena. Cada item: gate + evidência +
`depende_de` + `acoes_permitidas=[]`; sequência topológica em
`lab/swarm/w2-73-touch2/matriz.json`. Diagnósticos obrigatórios:
`irq_storm`, `frame_invalido`, `checksum_falha`, `reset_recuperacao`,
`slot_sem_up`.

## Checker fail-closed

`lab/swarm/w2-73-touch2/check_touch2.py <plano.json>`: bloqueia flags
≠ seguras, qualquer autorização de flash/SPI/raw/IRQ-HW/fw-HW/reset
real, ações agora ou por item não vazias, chip/compatible/registradores/
timings/resolução/limiar assertados, frame real, quarentena incompleta
ou violada, item desconhecido/ausente/duplicado, estado fora de
{desenho, quarentena}, gate/evidência vazios, `depende_de` divergente
da matriz, sequência incompleta ou fora de ordem topológica,
diagnóstico obrigatório ausente. Teto:
`DESENHO_COMPLETO_PEDIR_REVISAO_EXECUCAO_PROIBIDA`.
Fixtures: 1 pass + 32 fails de 1 defeito (`run.sh`).

## Próximos gates (fora desta lane, pedem revisão)

1. Fonte do protocolo (datasheet/DT vendor) p/ registradores+checksum.
2. fw/config no rootfs na ordem do recibo 6.6, re-medir storm.
3. Parser/slots contra trace sintético versionado; HW é outra decisão.
