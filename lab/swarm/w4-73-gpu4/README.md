# w4-73-gpu4

Stack userspace e validação GPU Mali-G720 (rodin/MT6899, kernel 7.3):
seleção Mesa, shader compiler, conformidade Vulkan e OpenGL/GLES,
fence/syncobj, dma-buf/GBM, orçamento de memória e crash dump.
**NAO-FLASHABLE** — desenho offline, sem execução de hardware, sem
autorização de flash, sem número inventado (extensões, timeout,
orçamento ou tamanho de dump).

- `manifest.json` — estado atual (G0 pass-offline, 0/8 subsistemas; 8% offline, 0% HW)
- `check_gpu4.py` — checker fail-closed (stdlib): `python3 check_gpu4.py manifest.json`
- `fixtures/` — 34 fixtures (1 pass + 33 fail)
- `run.sh` — checker no manifesto + fixtures fail devem reprovar + testes
- Doc completa: `docs/swarm/w4-73-gpu4.md`; testes: `tests/test_swarm_w4_73_gpu4.py`
