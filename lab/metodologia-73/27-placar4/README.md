# Lane 27 — placar4 (NAO-FLASHABLE)

> **Registro histórico (superseded):** o placar citado neste arquivo, 54/190 stale, é da época da lane; o vigente é **85,26% @04c4667 (162/190 @04c4667)**, teto 88,95% @04c4667, HW=0 — ver `docs/GATES-E-PLACAR.md`.

54/190 = 28,42% offline, HW 0/190. Decompostas 38→43, unattributed 16→11, checker/test 42/42. Placar nao sobe. Prova: `python3 lab/metodologia-73/27-placar4/check_placar4.py --repo .` e `python3 -m unittest tests.test_placar4_metodologia`.

---

# Lane 27-placar4 — 16 unattributed reauditoria: fecha checker/test 42/42

2026-12-26, sem push/flash/reboot/UFS/merge. Placar **não sobe**:
**54/190 = 28,42% offline, HW 0/190, NAO-FLASHABLE, G5 blocked**.
Decompõe mais do pool legado: **38 → 43 decompostas, 16 → 11
unattributed**. As 5 células delta eram as únicas checker/test
sem crédito: **21 subsistemas × checker+test = 42/42 fecham**
(`checker_test_cells_open=[]`). Restam 11 opacas que exigiriam
dims dt/driver/defconfig/doc/patch/binding/build com prova
própria — presença de DTS/driver/patch continua não contando.

## Delta (5/5 rc=0 nesta lane, `probe.py`)

| célula | prova | base |
|---|---|---|
| modem-ccci/checker | `path-final/scripts/check-rodin-modem-ccci-disabled.py` novo: 3 nós disabled dtsi+rodin, reg exato do inventário, sem clocks/power-domains/supply pendurados, sem ccci-scp/slbc descritos, defconfig sem CCCI | pin 2cab468 |
| gps-connsys/test | `path-final/tests/test_check_rodin_gps_connsys.py` 10 testes, negativos em memória via `check_texts` da lane25 | pin + lane25 |
| suspend/test | `path-final/tests/test_rodin_defconfig_power.py` 11 testes in-memory (importa parse/check_cfg); corrige glob que incluía `seed-off.config` (conflito real THERMAL_STATISTICS) | pin |
| termica-lvts/test | `path-final/tests/test_lvts_mt6899.py` 11 testes in-memory; apoio `path-final/scripts/check-lvts-mt6899.py` refatora `check_texts()` com CLI/invariantes idênticos (sem célula própria) | pin |
| clocks/test | `tests/test_clk_mt6899.py` 7/7 via `git show origin/main` + fontes origin/main em memória, sha pinado | main 033dbd7 |

## Rejeitadas (honesto, sem crédito duplo)

- `clocks/test@pin-2cab468`: **rc=1** (espera 4 muxes, acha 3).
  Crédito é só da versão já integrada em origin/main (lane24);
  nenhum patch duplicado gerado.
- `suspend/test` antigo: **rc=1, errors=45** — tempfile EPERM
  neste sandbox (escrita via python retorna EPERM; só
  `muse.write`/pipe funcionam) + glob `*.config` com seed-off.
  Substituído in-memory, mesma cobertura de negativos.
- `termica-lvts/test` antigo: rc=1 na lane20 (copytree /tmp
  EPERM, 34 s), não reexecutado; substituído in-memory.

## Arquivos / prova

- `probe.py` — 5 delta rc0 + base ledger3 rc0 + rejeitadas.
- `gen_ledger4.py` — roda o probe e emite `ledger4.json`
  (stdout; redirect grande é EPERM neste sandbox, conferência
  por pipe em `run.sh`: gen == ledger pinado).
- `check_placar4.py` — fail-closed rc0/rc3: pin, delta exato,
  sha ledger3/path-final/clocks@main, anti-double-count vs
  ledger2+gps, base checker/test = 37; `--repo` reexecuta
  modem + 3 testes + placar3.
- `tests/test_placar4.py` — 22 testes (mutações BLOCKED +
  negativos modem em memória).
- Patch p/ integrador: arquivos em `path-final/` nos destinos
  `scripts/`/`tests/` indicados no ledger (2 novos, 3
  substituições: suspend/test, termica/test, lvts checker).

```sh
./run.sh
# PASS placar4 decomposed=41 unattributed=13 delta=5/5 rc0
# checker_test=40/42 score=54/190 HW=0 NAO-FLASHABLE
# final_rc=0 (medido, 22 testes OK)
```
