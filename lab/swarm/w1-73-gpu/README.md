# w1-73-gpu

Desenho offline Mali-G720/Panthor (rodin/MT6899, kernel 7.3).
**NAO-FLASHABLE** — sem execução de hardware, sem autorização de flash.

- `manifest.json` — estado atual (G0 pass-offline, resto pendente/bloqueado; 8% offline, 0% HW)
- `check_gpu.py` — checker fail-closed (stdlib): `python3 check_gpu.py manifest.json`
- `fixtures/` — 24 fixtures (1 pass + 23 fail)
- `run.sh` — checker no manifesto + fixtures fail devem reprovar + testes
- Doc completa: `docs/swarm/w1-73-gpu.md`; testes: `tests/test_swarm_w1_73_gpu.py`
