# w5-73-disp5 — composição DRM: planos/formatos/FB (7.3)

**NAO-FLASHABLE, HW=0, `authorizes=false`, verdict BLOCKED.**
Offline, stdlib apenas. Sem push nesta lane.

- `matriz.json` — canônica: painel 1220×2712 (único dado conhecido),
  `NAO_EXTRAIDO`, composição/proveniência null, gates `NAO-RODADO`.
- `disp5_check_planos.py` — valida a descrição da composição (planos
  primary/overlay/cursor, formatos packed, zpos, rotações, escala) e
  recalcula stride/tamanho exatos do FB primário. Qualquer dúvida =
  FAIL (exit 1); sem argumentos = exit 2.
- `fixtures/` — 44 JSON de 1 linha: 6 pass de forma (sintéticas, não
  são a composição real) + 38 fail, um motivo cada.
- `run.sh` — roda o checker na matriz + fixtures pass.

Uso: `./run.sh` ou `python3 disp5_check_planos.py <arquivo.json> [...]`.
Testes: `python3 -m unittest tests.test_swarm_w5_73_disp5` (da raiz).
Detalhe e política: `docs/swarm/w5-73-disp5.md`.
