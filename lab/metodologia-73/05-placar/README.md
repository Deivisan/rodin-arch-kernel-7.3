# 05-placar — ledger 190 células do placar 7.3 (NAO-FLASHABLE)

> **Registro histórico (superseded):** o placar citado neste arquivo, 54/190 stale, é da época da lane; o vigente é **85,26% @04c4667 (162/190 @04c4667)**, teto 88,95% @04c4667, HW=0 — ver `docs/GATES-E-PLACAR.md`.

> **Lane09 reauditoria (2026-12-26, HEAD `2cab468`):** 21/22 provas antigas
> re-rodadas rc=0; `clocks/test` **revogado** (`test_clk_mt6899` rc=1,
> mux 3≠4). +15 células com prova nova rc=0. Líquido **36 decompostas /
> 18 unattributed** (`36+18=54`). Placar **não sobe**: 54/190, HW 0.

Placar **não sobe**: **54/190 = 28,42% offline, HW 0/190**, G5 `blocked`,
zero flash/reboot/UFS/GPT/DL0. Esta lane só decompõe parte do pool legado.

## Resultado medido (2026-12-26)

- **Decompostas com prova: 36** · **unattributed: 18** · invariante
  `36 + 18 = 54` (checker fail-closed).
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

Atribuídas (36, incl. lane09): `boot-dt/build` (teste QEMU stub),
`pinctrl/{checker,test}`, `display/{checker,test}`, `gpu/checker`,
`touch/{checker,test}`, `audio/checker`, `wifi-bt/{checker,test}`,
`camera/checker`, `sensores/test`, `termica-lvts/checker`,
`charger/{checker,test}`, `usb/checker`, `ufs/checker`,
`opp-cpufreq/test`, `nfc/{checker,test}`, `fingerprint/{checker,test}`,
`boot-dt/{checker,test}`, `clocks/checker` (test revogado),
`iommu-smi/{checker,test}`, `gpu/test`, `audio/test`, `modem-ccci/test`
(runner próprio, não unittest), `camera/test`, `sensores/checker`,
`termica-lvts/test`, `usb/test`, `ufs/test`.
Sem nenhuma: `suspend`, `gps-connsys` (connsys já prova `wifi-bt`).

Rejeitadas/revogadas lane09 (registradas em `ledger.json`):
`clocks/test` rc=1 (mux 3≠4); `opp-cpufreq/checker` exige DTB+fdtget;
`boot-dt/image` é da árvore stage16; `suspend`/`gps-connsys` sem prova
específica; alternativa de clocks recusada por double-count semântico.

## Arquivos

- `ledger.json` — 190 células, 36 atribuídas com evidência+sha256.
- `fixtures/*.json` — 9 mutações negativas declaradas (inflar placar,
  HW inventado, G5 pass, evidência de papel swarm, comando fake, rc≠0…)
  aplicadas por `test_fixtures_negativas`; todas têm que dar BLOCKED.
- `gen_ledger.py` — regenera o ledger a partir do repo (sha256 ao vivo).
- `check_placar_ledger.py` — checker fail-closed (rc=0 PASS / rc=3
  BLOCKED): pin 54/190, `pct_x100=2842` recomputado half-up, HW=0,
  taxonomia exata, `decomposed+unattributed=54`, ref única
  anti-double-count, kind casa com a dim, tipos estritos, G5 blocked;
  com `--repo` confere existência+sha256 de cada evidência.
- `test_placar_ledger.py` — 20 testes (mutações + fixtures + sha no repo).
  Checker lane09 também barra: ref de papel (`lab/swarm/`, `docs/swarm/`,
  `tests/test_swarm_*`), `command` que não cita a evidência e
  `rejected_attempts` vazio/duplicado.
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
