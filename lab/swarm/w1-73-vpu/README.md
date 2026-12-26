# w1-73-vpu

Desenho offline VPU/codec (rodin/MT6899, kernel 7.3).
**NAO-FLASHABLE** — sem execução de hardware, sem autorização de flash.

- `manifest.json` — estado atual (G0 pass-offline, resto pendente/bloqueado; 8% offline, 0% HW)
- `check_vpu.py` — checker fail-closed (stdlib): `python3 check_vpu.py manifest.json`
- `fixtures/` — 32 fixtures (1 pass + 31 fail)
- `run.sh` — manifesto + pass, toda fail-* reprova, testes
- Doc: `docs/swarm/w1-73-vpu.md`; testes: `tests/test_swarm_w1_73_vpu.py`
