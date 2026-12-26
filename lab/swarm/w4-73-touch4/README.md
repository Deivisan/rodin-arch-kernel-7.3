# w4-73-touch4 — touch Goodix SPI 7.3: integração offline (NAO-FLASHABLE)

HW0. Zero flash/reboot/UFS/escrita SPI real/raw forçado/IRQ em HW/
carregar fw/reset real/injeção em HW/wake em HW/trace real/probe em
HW/abrir evdev em HW/alterar DT em HW. Sem push nesta lane. Wave4
sobre `w3-73-touch3` (verificação), `w2-73-touch2` (protocolo/estados)
e `w1-73-touch` (subsistema/quarentena): aqui o desenho é de
**prontidão de integração** — rastreabilidade, binding/DT/Kconfig,
probe/remove, cleanup, locks, PM e matriz de lacunas, tudo offline.

- `matriz.json`: 24 itens × gate × evidência × `depende_de` (DAG),
  `acoes_permitidas=[]`, `sequencia_topologica` completa, mais
  diagnósticos, cenários sintéticos e invariantes obrigatórias.
- Itens: herança w3, quarentenas chip/protocolo, elétrica/DT,
  gesto-wake e stylus, rastreabilidade requisito→evidência, auditoria
  binding upstream, contrato DT-schema, dependências Kconfig/build,
  ciclo probe/remove, cleanup simétrico, devm, lock ordering,
  contexto IRQ-thread/SPI, alocação por contexto, PM runtime×sistema,
  contrato firmware-loader, ordem de registro input, ABI evdev,
  observabilidade offline, superfície sysfs/debugfs, revisão estática
  offline, matriz risco/lacunas, gate de revisão de integração.
- Nada assertado sem fonte: chip, compatible, registradores, checksum,
  timings, resolução, max_slots, limiares, tentativas, janela de
  coalescing, spi mode/frequência, trigger IRQ, polaridade de reset,
  alimentação, nome de firmware, pinctrl e clock ficam
  nulos/`nao_confirmado`; só frame/corpus sintéticos
  (`frame_real_usado=false`, `trace_real_usado=false`).
- Evidência herdada (6.6, w45-66-touch17): IRQ ~135/s + header SPI
  zero + GPIO9 low não separa raw forçado de fw/config ausente; ack
  errado, reset preso e IC sem frame seguem cenários não eliminados —
  nesta wave são lacunas com gate, não conclusões.
- `check_touch4.py`: fail-closed com allowlist de campos (desconhecido
  bloqueia, inclusive em item), listas obrigatórias exatas sem
  duplicado, DAG e sequência topológica; teto
  `DESENHO_COMPLETO_PEDIR_REVISAO_EXECUCAO_PROIBIDA`.
- `fixtures/`: 1 pass + 69 fails de 1 defeito. Rodar `./run.sh`.
