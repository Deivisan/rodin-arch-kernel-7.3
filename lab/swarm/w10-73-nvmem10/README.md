# w10-73-nvmem10 — falha/fallback de consumidores nvmem

NAO-FLASHABLE, HW=0, authorizes=false. Zero leitura/escrita NVRAM
(`nvram_mode=none`). Ver `docs/swarm/w10-73-nvmem10.md`.

- `nvmem10_model.py` — validador fail-closed (`validar_plano`)
- `nvmem10_check.py <plano.json>` — CLI 0 PASS / 1 FAIL / 2 ilegível
- `fixtures/` — 4 pass + 28 fail
