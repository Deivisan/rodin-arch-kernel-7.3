# w6-73-disp6 — pipeline de cor DRM: LUT/CTM/HDR/brilho (7.3)

**NAO-FLASHABLE, HW=0, `authorizes=false`, verdict BLOCKED.**
Offline, stdlib apenas. Sem push nesta lane.

- `matriz.json` — canônica: painel 1220×2712 (único dado conhecido),
  `NAO_EXTRAIDO`, cor/proveniência null, gates `NAO-RODADO`.
- `disp6_check_cor.py` — valida a descrição do pipeline de cor
  (espaço/codificação/faixa, curva, LUTs degamma/gamma, CTM, HDR,
  brilho) e recalcula tamanho de LUT, soma de linha da CTM e total
  de níveis de brilho. Qualquer dúvida = FAIL (exit 1); sem
  argumentos = exit 2.
- `fixtures/` — 50 JSON de 1 linha: 6 pass de forma (sintéticas, não
  são o pipeline real) + 44 fail, um motivo cada.
- `run.sh` — roda o checker na matriz + fixtures pass.

Uso: `./run.sh` ou `python3 disp6_check_cor.py <arquivo.json> [...]`.
Testes: `python3 -m unittest tests.test_swarm_w6_73_disp6` (da raiz).
Detalhe e política: `docs/swarm/w6-73-disp6.md`.
