# w2-73-gpu2

Ciclo de vida GPU Mali-G720 (rodin/MT6899, kernel 7.3): DVFS/OPP,
devfreq, thermal, IOMMU-coherency, runtime-PM, suspend/resume,
fault-recovery e ABI userspace. **NAO-FLASHABLE** — desenho offline,
sem execução de hardware, sem autorização de flash, sem número de
hardware inventado.

- `manifest.json` — estado atual (G0 pass-offline, 0/8 subsistemas; 8% offline, 0% HW)
- `check_gpu2.py` — checker fail-closed (stdlib): `python3 check_gpu2.py manifest.json`
- `fixtures/` — 27 fixtures (1 pass + 26 fail)
- `run.sh` — checker no manifesto + fixtures fail devem reprovar + testes
- Doc completa: `docs/swarm/w2-73-gpu2.md`; testes: `tests/test_swarm_w2_73_gpu2.py`
