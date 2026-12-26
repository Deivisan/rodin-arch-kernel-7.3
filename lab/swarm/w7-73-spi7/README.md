# w7-73-spi7 — header-zero quarentena (rodin/MT6899, Linux 7.3)

NAO-FLASHABLE, HW=0, `authorizes=false`. Sem flash/reboot/fastboot/
UFS, sem SPI real/probe/retry/raw, sem push nesta lane.
Owns: `lab/swarm/w7-73-spi7/**`, `docs/swarm/w7-73-spi7.md`,
`tests/test_swarm_w7_73_spi7.py`.

- `spi7_modelo.py` — matriz canônica (módulo único `spi7_`).
- `spi7_check.py <matriz.json>` — checker fail-closed, exit 0/1.
- `matriz.json` — estado máquina-legível; `header-zero.md` — análise.
- `fixtures/` — 1 válida PASS + 24 mutações FAIL.

Teste: `python3 -B -m unittest tests.test_swarm_w7_73_spi7`
(a partir da raiz da árvore).
