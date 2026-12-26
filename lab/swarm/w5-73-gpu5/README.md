# w5-73-gpu5

Segurança, isolamento e confiança GPU Mali-G720 (rodin/MT6899, kernel
7.3): isolamento de address space, sandbox de shader, assinatura de
firmware, contexto seguro, preempção/prioridade, particionamento de
cache, gating de debug e auditoria de faults. **NAO-FLASHABLE** —
desenho offline, sem execução de hardware, sem autorização de flash,
sem número inventado (contagens, tamanhos ou timeouts).

- `manifest.json` — estado atual (G0 pass-offline, 0/8 subsistemas; 8% offline, 0% HW)
- `gpu5_check.py` — checker fail-closed (stdlib): `python3 gpu5_check.py manifest.json`
- `fixtures/` — 40 fixtures (1 pass + 39 fail)
- `run.sh` — checker no manifesto + fixtures fail devem reprovar + testes
- Doc completa: `docs/swarm/w5-73-gpu5.md`; testes: `tests/test_swarm_w5_73_gpu5.py`
