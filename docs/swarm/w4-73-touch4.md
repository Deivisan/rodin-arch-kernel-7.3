# w4-73-touch4 — touch Goodix SPI no 7.3: integração offline (HW0, NAO-FLASHABLE)

Quarta lane 7.3 do touch, sobre `w1-73-touch` (subsistema/quarentena),
`w2-73-touch2` (protocolo/estados) e `w3-73-touch3` (verificação:
modelo/invariantes/fuzz/replay). Esta wave não redesenha protocolo nem
verificação: desenha a **prontidão de integração** — como um futuro
driver seria auditado antes de qualquer HW: rastreabilidade
requisito→evidência, binding/DT/Kconfig sem assertar, probe/remove com
cleanup simétrico e devm, lock ordering, contexto IRQ-thread/SPI,
alocação por contexto, PM runtime×sistema, contrato de
firmware-loader, ordem de registro do input, superfície
sysfs/debugfs, revisão estática e matriz de risco/lacunas. Zero
flash/reboot/UFS/escrita SPI real/raw forçado/IRQ em HW/carregar
fw/reset real/injeção em HW/wake em HW/trace real/probe em HW/abrir
evdev em HW/alterar DT em HW; sem push. `executar=false`,
`authorizes=false`, `declares_fix=false`, `hypothesis_only=true`.

## Base (fonte, não chute)

- w45-66-touch17 (6.6): IRQ ~135/s + header SPI zero + GPIO9 low não
  separa raw forçado de fw/config ausente; ack errado, reset preso e
  IC sem frame seguem não eliminados. Na wave4 são lacunas com gate de
  saída na matriz de risco — nunca fechadas por afirmação.
- w1–w3: chip, compatible, registradores, checksum, gesto-wake e
  stylus sem fonte. Wave4 soma a **quarentena elétrica/DT**: spi
  mode/frequência, trigger de IRQ, polaridade de reset, alimentação,
  pinctrl, clock e nome de firmware também sem fonte — todos nulos.
  Auditoria de binding upstream é procedimento de busca com fonte,
  não resultado: ausência mantém quarentena, nunca cria compatible.

## Matriz (24 itens, DAG)

Herança w3 + 4 quarentenas → rastreabilidade → binding → DT-schema/
Kconfig → probe/remove → cleanup → devm/revisão estática e locks →
contexto IRQ/SPI → alocação/PM → firmware-loader → registro input →
ABI evdev; observabilidade → superfície sysfs; risco/lacunas e gate
de revisão fecham a DAG. Cada item: gate + evidência + `depende_de` +
`acoes_permitidas=[]`; sequência topológica em
`lab/swarm/w4-73-touch4/matriz.json`. Obrigatórios: 12 diagnósticos
(+`probe_falha_cleanup`, `lock_inversao`, `pm_transicao_invalida`,
`registro_input_precoce`), 14 cenários sintéticos (+probe falha no
meio, remove durante IRQ, suspend durante probe, fw timeout) e 11
invariantes (+cleanup simétrico, sem registro antes de pronto, lock
ordering total, remove não deixa slot).

## Checker fail-closed

`lab/swarm/w4-73-touch4/check_touch4.py <plano.json>`: allowlist de
campos (desconhecido bloqueia, inclusive dentro de item), bloqueia
flags ≠ seguras, qualquer autorização de flash/SPI/raw/IRQ-HW/fw-HW/
reset/injeção/wake/trace real/probe-HW/evdev-HW/DT-HW, ações agora ou
por item, qualquer parâmetro assertado sem fonte (incl. elétricos/DT),
frame/trace real, não-sintético, fuzz/replay/modelo não
determinístico/exaustivo, rastreabilidade/cleanup/lock não modelados,
listas obrigatórias divergentes ou duplicadas, quarentena violada,
item desconhecido/ausente/duplicado, estado fora de
{desenho, quarentena}, gate/evidência vazios, `depende_de` divergente
da matriz, sequência incompleta/duplicada/fora de ordem. Teto:
`DESENHO_COMPLETO_PEDIR_REVISAO_EXECUCAO_PROIBIDA`.
Fixtures: 1 pass + 69 fails de 1 defeito (`run.sh`).

## Próximos gates (fora desta lane, pedem revisão)

1. Fonte do protocolo/DT (datasheet/DT vendor) p/ chip, registradores,
   checksum e parâmetros elétricos saírem da quarentena.
2. Implementar modelo/fuzz/replay (w3) e esqueleto auditável contra a
   rastreabilidade w4, só offline, com revisão estática registrada.
3. Probe/IRQ/fw/wake em HW são decisão separada, com OK explícito do
   Deivison — nada aqui autoriza; NAO-FLASHABLE permanece.
