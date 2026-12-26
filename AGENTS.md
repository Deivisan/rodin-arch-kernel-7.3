# AGENTS
- Cota: 50 lanes 7.3 + 50 lanes 6.6 (separadas).
- Lane densa multi-arquivo, owns próprios lab/swarm/<lane>/, docs/swarm/<lane>.md, tests/test_swarm_<lane>.py
- Anti-bloqueio: fail-closed testes negativos (vazio/"false"/bool-int/negativo/SHA/rc!=0); check delta zero sem IP 100.x/caminho-home/segredo/CRC/.pyc; módulos únicos prefixados; fonte primária DTS/headers vendor antes de "desconhecido"; sem PR duplicado/filho, corrigir raiz.
- Publicação: git push em lote, nunca API blob-a-blob (rate-limit).
- Workflows: mini-builds 1-5min, nunca compilação completa esperando; cache, matrix por subsistema, timeout-minutes 5.
- Travas: NAO-FLASHABLE, zero flash/reboot/UFS/GPT/DL0, zero merge sem revisão, sem dados privados.
- Signed-off-by: Deivinho (Muse) <deivinho@muse.ai>
