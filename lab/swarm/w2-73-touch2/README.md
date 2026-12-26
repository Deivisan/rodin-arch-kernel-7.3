# w2-73-touch2 — touch Goodix SPI 7.3: protocolo/estados (offline, NAO-FLASHABLE)

HW0. Zero flash/reboot/UFS/escrita SPI real/raw forçado/IRQ em HW/
carregar fw/reset real. Sem push nesta lane. Wave2 sobre `w1-73-touch`
(matriz de subsistema); aqui o desenho é de protocolo e estados.

- `matriz.json`: 15 itens × gate × evidência × `depende_de` (DAG),
  `acoes_permitidas=[]`, `sequencia_topologica` completa.
- Itens: máquina de estados init, registradores (quarentena), checksum
  (quarentena), parser de frame sintético, slots multitouch, transformação
  de coordenadas, pressão/área, palm-rejection, gesto-wake (quarentena),
  stylus (quarentena), ack IRQ/coalescing, backoff storm + diagnóstico,
  recuperação ESD/reset, fw ordem/rollback, suspend/resume.
- Nada assertado sem fonte: chip, compatible, registradores, timings,
  resolução e limiar de storm ficam nulos/`nao_confirmado`; só frame
  sintético (`frame_real_usado=false`).
- Evidência herdada (6.6, w45-66-touch17): IRQ ~135/s + header SPI zero +
  GPIO9 low não separa raw forçado de fw/config ausente.
- `check_touch2.py`: fail-closed, valida DAG (depende_de idêntico à
  matriz, sequência topológica) e diagnósticos obrigatórios; teto
  `DESENHO_COMPLETO_PEDIR_REVISAO_EXECUCAO_PROIBIDA`.
- `fixtures/`: 1 pass + 32 fails de 1 defeito. Rodar `./run.sh`.
