# w3-73-touch3 — touch Goodix SPI no 7.3: verificação offline (HW0, NAO-FLASHABLE)

Terceira lane 7.3 do touch, sobre `w1-73-touch` (matriz de subsistema,
quarentena chip/compatible) e `w2-73-touch2` (protocolo/estados,
parser/slots/ack/storm). Esta wave não redesenha o protocolo: desenha
como **provar o desenho sem hardware** — modelo de transições
exaustivo, invariantes, injeção de falhas sintéticas, fuzz e replay
determinísticos, contrato evdev e propriedades de ack/coalescing/
storm/suspend. Zero flash/reboot/UFS/escrita SPI real/raw forçado/IRQ
em HW/carregar fw/reset real/injeção em HW/wake em HW/trace real; sem
push. `executar=false`, `authorizes=false`, `declares_fix=false`,
`hypothesis_only=true` em tudo.

## Base (fonte, não chute)

- w45-66-touch17 (6.6): IRQ ~135/s + header SPI zero + GPIO9 low não
  separa raw forçado de fw/config ausente; ack errado, reset preso e
  IC sem frame seguem cenários alternativos não eliminados. Na wave3
  cada um vira cenário sintético obrigatório — a incerteza é
  modelada, nunca resolvida por afirmação.
- w1/w2-73-touch: chip, compatible, registradores, checksum,
  gesto-wake e stylus sem fonte. Consequência: continuam em
  **quarentena**; timings, resolução, max_slots, limiares de
  storm/palm, teto de tentativas de reset e janela de coalescing são
  parâmetros nulos a calibrar com fonte, nunca números assertados.

## Matriz (19 itens, DAG)

Herança w2 → modelo exaustivo → invariantes → injeção sintética →
fuzz determinístico → replay → contrato evdev ABS_MT → pressão/área
omitida → palm por propriedades; modelo+replay → ack/coalescing →
storm/backoff → ESD/limite → intercalação suspend/resume (com
fw/config e gesto em quarentena); diagnóstico offline e regressão de
corpus versionado fecham a DAG. Cada item: gate + evidência +
`depende_de` + `acoes_permitidas=[]`; sequência topológica em
`lab/swarm/w3-73-touch3/matriz.json`. Obrigatórios: 8 diagnósticos
(incl. `transicao_invalida`, `ack_antes_leitura`), 10 cenários
sintéticos (header zero … coordenada fora de intervalo) e 7
invariantes (sem evento sem frame válido, sem slot fantasma, ack após
leitura, erro não emite evento, sem wake sem fonte, sem ação HW,
replay determinístico).

## Checker fail-closed

`lab/swarm/w3-73-touch3/check_touch3.py <plano.json>`: allowlist de
campos (desconhecido bloqueia, inclusive dentro de item), bloqueia
flags ≠ seguras, qualquer autorização de flash/SPI/raw/IRQ-HW/fw-HW/
reset real/injeção-HW/wake-HW/trace real, ações agora ou por item não
vazias, qualquer parâmetro assertado sem fonte, frame/trace real,
não-sintético, fuzz/replay/modelo não determinístico/exaustivo,
quarentena incompleta ou violada, diagnóstico/cenário/invariante
obrigatório ausente, item desconhecido/ausente/duplicado, estado fora
de {desenho, quarentena}, gate/evidência vazios, `depende_de`
divergente da matriz, sequência incompleta/duplicada/fora de ordem
topológica. Teto:
`DESENHO_COMPLETO_PEDIR_REVISAO_EXECUCAO_PROIBIDA`.
Fixtures: 1 pass + 53 fails de 1 defeito (`run.sh`).

## Próximos gates (fora desta lane, pedem revisão)

1. Fonte do protocolo (datasheet/DT vendor) p/ chip/registradores/
   checksum saírem da quarentena.
2. Implementar modelo/fuzz/replay contra corpus sintético versionado
   e registrar seed/hash; divergência de saída bloqueia.
3. fw/config no rootfs na ordem do recibo 6.6 e re-medição de storm
   são decisão de HW separada, com OK explícito — nada aqui autoriza.
