# STAGING power-config — Orquestrador 4/5, rodin 7.3 NAO-FLASHABLE HW=0

Base auditada: `~/workspace/kernel/orch73/orch4-power` e2325e3
(orq4-power-local), sem editar worktree, sem push/merge, zero
flash/reboot/UFS/DL0/carga. Busca estreita timeout 30, teste 60.

## Paths

- `~/workspace/kernel/orch73/orch4-staging/power-config/AUDIT.md`
- `~/workspace/kernel/orch73/orch4-staging/power-config/rodin-73-power-thermal.config`
- `~/workspace/kernel/orch73/orch4-staging/power-config/check_power_config.py`
- `~/workspace/kernel/orch73/orch4-staging/power-config/test_power_config.py`
- `~/workspace/kernel/orch73/orch4-staging/power-config/STAGING.md`

## sha256

```
9c6a98b5f757d8aee73fb1b6ed024ed185b9c9f9d439ef6c1c5938bea2b7550d  AUDIT.md
606a431030a27eb95e68adec22941abbcaac8965d9fb1582c2dc2485143a2ed4  rodin-73-power-thermal.config
23fe0bff31bc08171e06d0af3db34e52711d586ca19c952edf8c8d5a95aa4087  check_power_config.py
9b280d2c04d7939c21fd95b683f95902e1ce13915e54203bcd83f911c8260431  test_power_config.py
```

## Provas (medidas nesta lane)

- `timeout 60 python3 -B check_power_config.py --audit` rc=0:
  94 achados (40 PERIGOSO, 15 MORTO-Y, 11 FALTANTE, gauge
  `BATTERY_BQ27XXX=y` sem `_I2C`, `HWMON=n`, 25 CONFLITO
  fragmento×defconfig). Critico: `CHARGER_BQ25980=y` defconfig:732.
- `timeout 60 python3 -B check_power_config.py` rc=0:
  `PASS efetivo corrigido: 22 required, 73 forbidden fora, DTS disabled`
  (efetivo = defconfig sobrescrito pelo fragmento corrigido;
  DTS charger-battery sem `status="okay"`, LVTS/thermal-zones presentes).
- `timeout 60 python3 -B -m unittest test_power_config` rc=0:
  9 testes OK em 0.660s — inclui mutantes fail-closed:
  BQ25980=y→rc1, gauge=y→rc1, remover POWER_SUPPLY→rc1,
  duplicado/malformado→rc2, arquivo ausente→rc2, DTS okay→rc1.
- `python3 -B -m py_compile check_power_config.py test_power_config.py` ok.
- Worktree `orch4-power`: `git status --short` vazio (nao editada).

## Limites honestos / proximo passo

- Nao e prova de compilacao: fragmento nao passou por
  merge_config/olddefconfig na arvore 7.3 pinada (local build machine).
  Simbolos promptless/select e depends de `MTK_LVTS_THERMAL`
  (HWMON) precisam conferir no `.config` resolvido; simbolos
  local-only/vendor sao guard, nao driver.
- Aplicar = merge + olddefconfig + savedefconfig + round-trip no
  local build machine, depois re-rodar este checker contra o novo defconfig;
  nunca editar savedefconfig na mao. HW segue 0, placar nao move.
