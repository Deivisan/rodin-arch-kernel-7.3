# w6-73-gpu6

Caminho de dados de renderização GPU Mali-G720 (rodin/MT6899, kernel
7.3): layout de tiling, compressão de framebuffer, formatos de cor e
de textura comprimida, resolve MSAA, depth/stencil, modelo de banda
de memória e acoplamento com o scanout do display. **NAO-FLASHABLE** —
desenho offline, sem execução de hardware, sem autorização de flash,
sem número inventado (tiles, compressão, formatos ou banda).

- `manifest.json` — estado atual (G0 pass-offline, 0/8 subsistemas; 8% offline, 0% HW)
- `gpu6_check.py` — checker fail-closed (stdlib): `python3 gpu6_check.py manifest.json`
- `fixtures/` — 41 fixtures (1 pass + 40 fail)
- `run.sh` — checker no manifesto + fixtures fail devem reprovar + testes
- Doc completa: `docs/swarm/w6-73-gpu6.md`; testes: `tests/test_swarm_w6_73_gpu6.py`
