# 05-placar — ledger 190 células do placar 7.3 (NAO-FLASHABLE)

Placar **não sobe**: **54/190 = 28,42% offline, HW 0/190**, G5 `blocked`,
zero flash/reboot/UFS/GPT/DL0. Esta lane só decompõe parte do pool legado.

## Resultado medido (2026-12-26)

- **Decompostas com prova: 22** · **unattributed: 32** · invariante
  `22 + 32 = 54` (checker fail-closed).
- Taxonomia nova proposta: 21 subsistemas (matriz da metodologia) × 9
  dimensões de evidência (`dt, driver, defconfig, checker, test, doc,
  patch, binding, build`) + `boot-dt/image` = **190 cell_ids únicos**
  (`<subsistema>/<dim>`).
- A lista original das 54 legadas **não existe no repo** — só o pin
  54/190 (`docs/swarm/w1-73-placar.md`, fonte: inventário de 277
  stagings preservados) e os 21 subsistemas `not-reaudited`. Atribuir
  ≠ recuperar a lista original; os 21 seguem `not-reaudited`.

## Regra de prova (estrita)

Célula só é atribuída com checker/teste específico do subsistema
**rodado nesta lane com rc=0**, ref relativa ao repo consolidado e
sha256 do arquivo. **Presença não é prova**: DTS `disabled`, driver
esqueleto que recusa probe, patch e doc de papel (`lab/swarm`,
`docs/swarm`, `tests/test_swarm_*`) não atribuem célula. Um arquivo
prova no máximo uma célula (anti-double-count no checker).

Atribuídas (22): `boot-dt/build` (teste QEMU stub), `clocks/test`,
`pinctrl/{checker,test}`, `display/{checker,test}`, `gpu/checker`,
`touch/{checker,test}`, `audio/checker`, `wifi-bt/{checker,test}`,
`camera/checker`, `sensores/test`, `termica-lvts/checker`,
`charger/{checker,test}`, `usb/checker`, `ufs/checker`,
`opp-cpufreq/test`, `nfc/checker`, `fingerprint/checker`.
Sem nenhuma: `iommu-smi`, `modem-ccci`, `suspend`, `gps-connsys`.

Rejeitadas nesta lane (sem rc=0, registradas em `ledger.json`):
testes de status-coverage e LVTS com timeout >30s; checkers que exigem
DTB (sem `dtc` na VM); build Image+DTB documentado é da árvore irmã
stage16, não desta main; `check-rodin-cpufreq-cooling` rc=1;
`test_mt6899_compatibles`/`test_mt6899_phandles` rc=1.

## Arquivos

- `ledger.json` — 190 células, 22 atribuídas com evidência+sha256.
- `gen_ledger.py` — regenera o ledger a partir do repo (sha256 ao vivo).
- `check_placar_ledger.py` — checker fail-closed (rc=0 PASS / rc=3
  BLOCKED): pin 54/190, `pct_x100=2842` recomputado half-up, HW=0,
  taxonomia exata, `decomposed+unattributed=54`, ref única
  anti-double-count, kind casa com a dim, tipos estritos, G5 blocked;
  com `--repo` confere existência+sha256 de cada evidência.
- `test_placar_ledger.py` — 18 testes (mutações negativas + sha no repo).
- `run.sh` — checker (com `--repo` se existir) + testes.

```sh
./run.sh
python3 -B check_placar_ledger.py --repo ../../../73-consolidado-local/repo
python3 -B -m unittest test_placar_ledger -v
```

Nota: o repo consolidado estava mudando ao vivo durante a lane; se um
arquivo de evidência mudar, o checker com `--repo` bloqueia por sha —
reauditar e regenerar com `gen_ledger.py`, nunca editar o sha à mão.
Subir o placar continua exigindo prova nova auditada célula a célula
(ledger de deltas w3-73-placar3), nunca esta decomposição.
