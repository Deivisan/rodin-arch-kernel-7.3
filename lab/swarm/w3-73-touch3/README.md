# w3-73-touch3 — touch Goodix SPI 7.3: verificação offline (NAO-FLASHABLE)

HW0. Zero flash/reboot/UFS/escrita SPI real/raw forçado/IRQ em HW/
carregar fw/reset real/injeção em HW/wake em HW/trace real. Sem push
nesta lane. Wave3 sobre `w2-73-touch2` (protocolo/estados) e
`w1-73-touch` (subsistema/quarentena): aqui o desenho é de
**verificação** — modelo exaustivo, invariantes, injeção de falhas,
fuzz e replay, tudo sintético e determinístico.

- `matriz.json`: 19 itens × gate × evidência × `depende_de` (DAG),
  `acoes_permitidas=[]`, `sequencia_topologica` completa, mais
  diagnósticos, cenários sintéticos e invariantes obrigatórias.
- Itens: contrato de herança w2, quarentena chip/protocolo, modelo de
  transições exaustivo, invariantes fail-closed, injeção de falhas
  sintéticas, fuzz determinístico, replay de trace sintético, contrato
  evdev ABS_MT, pressão/área omitida, palm por propriedades, ack/
  coalescing por propriedades, storm/backoff, recuperação ESD com
  limite, ordem fw/config, gesto-wake (quarentena), stylus
  (quarentena), intercalação suspend/resume, diagnóstico/telemetria
  offline, regressão de corpus versionado.
- Nada assertado sem fonte: chip, compatible, registradores, checksum,
  timings, resolução, max_slots, limiar de storm, limiar de palm, teto
  de tentativas de reset e janela de coalescing ficam
  nulos/`nao_confirmado`; só frame/corpus sintéticos
  (`frame_real_usado=false`, `trace_real_usado=false`).
- Evidência herdada (6.6, w45-66-touch17): IRQ ~135/s + header SPI
  zero + GPIO9 low não separa raw forçado de fw/config ausente; ack
  errado, reset preso e IC sem frame seguem cenários não eliminados —
  nesta wave viram cenários sintéticos obrigatórios, não conclusões.
- `check_touch3.py`: fail-closed com allowlist de campos (campo
  desconhecido bloqueia), valida DAG, sequência topológica,
  diagnósticos/cenários/invariantes e determinismo declarado; teto
  `DESENHO_COMPLETO_PEDIR_REVISAO_EXECUCAO_PROIBIDA`.
- `fixtures/`: 1 pass + 53 fails de 1 defeito. Rodar `./run.sh`.
