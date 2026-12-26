# w3-73-gpu3

Sequência de bring-up e validação GPU Mali-G720 (rodin/MT6899,
kernel 7.3): probe-order, power-clock-reset, firmware-load,
mmu-fault, job-watchdog, display-handoff, perf-counters e
recovery-reset. **NAO-FLASHABLE** — desenho offline, sem execução de
hardware, sem autorização de flash, sem número de hardware inventado.

- `manifest.json` — estado atual (G0 pass-offline, 0/8 subsistemas; 8% offline, 0% HW)
- `check_gpu3.py` — checker fail-closed (stdlib): `python3 check_gpu3.py manifest.json`
- `fixtures/` — 29 fixtures (1 pass + 28 fail)
- `run.sh` — checker no manifesto + fixtures fail devem reprovar + testes
- Doc completa: `docs/swarm/w3-73-gpu3.md`; testes: `tests/test_swarm_w3_73_gpu3.py`
