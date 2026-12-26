# w5-73-therm5 — identidade térmica por `type`, nunca por índice

NAO-FLASHABLE, HW=0, cooling-maps=0, `authorizes=false` sempre.
Sem push/flash/reboot/UFS, sem escrita sysfs, sem cooler/trip inventado.

- `therm5_matrix.py` — constantes da lane (módulo único prefixado).
- `therm5_checker.py <manifesto.json> [--json]` — fail-closed,
  multi-erro; exit 0 PASS estrutural / 1 FAIL / 2 ilegível.
  PASS nunca autoriza flip/enable.
- `atual-identidade-por-type.json` — estado de desenho: zonas
  `cpu-thermal`/`gpu-thermal` disabled, bind por `type`,
  `indice_snapshot` efêmero, `cooling_maps=[]`.
- `fixtures/` — 20 fixtures negativas (bind por índice, type
  duplicado/alias, zona inventada/ausente, cooler/cooling-map,
  authorizes/flashable inválidos, ordem garantida, HW≠0, …).

Doc: `docs/swarm/w5-73-therm5.md`.
Testes: `python3 -B -m unittest tests.test_swarm_w5_73_therm5`.
