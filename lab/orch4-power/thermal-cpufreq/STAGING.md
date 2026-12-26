# STAGING — thermal-cpufreq (Orquestrador 4/5, power/thermal/charger)

Base auditada: `~/workspace/kernel/orch73/orch4-power` @ e2325e3
(orq4-power-local), NAO-FLASHABLE, HW=0. Sem push/merge, worktree não
editada (`git status` limpo), zero flash/reboot/UFS/DL0.

## Arquivos (sha256)

| Path | sha256 |
|---|---|
| `scripts/check-thermal-cpufreq-contract.py` | `f8042e7628a501c35bae6a732f69fccaf4c60bb05ea329244301bf82df56e859` |
| `tests/test_thermal_cpufreq_contract.py` | `1a4da87151ef231ed8ed6aee64c20ce7b6e3a8e86e1b744bfbf94ec5231bf623` |
| `docs/CONTRACT-thermal-cpufreq.md` | `f51ac630f8a102c25be61713c9299c8d0372da39f6021cc757d87a27519992ea` |
| `STAGING.md` | (este arquivo) |

Fontes auditadas (sha256 na base): `mt6899.dtsi` 094310bd…,
`mt6899-opp-cpufreq.dtsi` 2e58693b…, `rodin-73-opp-cpufreq.config`
4a056759…, `rodin_defconfig` 636db5a1…, `mediatek-cpufreq-hw.c` 6221c0a9…

## Provas (timeout 60)

```
$ python3 scripts/check-thermal-cpufreq-contract.py ../../orch4-power
PASS: thermal/cpufreq contract (0 OPP inventada, 0 cooling, 29 zonas vendor inertes, cpufreq-hw+LVTS disabled)   # exit 0

$ python3 scripts/check-thermal-cpufreq-contract.py ../../orch4-power --strict-defconfig
FAIL: rodin_defconfig: CPUFREQ_DT=y / ARM_MEDIATEK_CPUFREQ=y /
      ARM_MEDIATEK_CPUFREQ_HW=ABSENT / CPU_THERMAL=y /
      DEVFREQ_THERMAL=y / CPU_IDLE_THERMAL=y                  # exit 1, esperado

$ python3 -m unittest -v tests/test_thermal_cpufreq_contract.py
Ran 15 tests in 4.495s — OK
$ python3 -m py_compile scripts/*.py tests/*.py  # OK
```

Testes negativos (mutação em cópia tmp, cada um FAIL exit 1): tabela
`operating-points-v2` inventada, `opp-hz`+`opp-microvolt`, `cooling-maps`,
`#cooling-cells`, `performance-domains`, cpufreq-hw `okay`, LVTS `okay`,
drift de trip 119000→85000, rename de zona, `CPUFREQ_DT=y` no fragmento,
`cpufreq_cooling_register` no driver, root inexistente. Comentário
mencionando OPP/cooling não conta como código (strip de comentários).

## Achado que bloqueia (não corrigido nesta lane)

`rodin_defconfig` diverge do fragmento correto: compila `CPUFREQ_DT` +
`ARM_MEDIATEK_CPUFREQ` (consomem OPP que não existe) e
`CPU/DEVFREQ/CPU_IDLE_THERMAL` (cooling sem cooler provado), sem
`ARM_MEDIATEK_CPUFREQ_HW`. Correção sugerida p/ quem edita a worktree:
alinhar ao `rodin-73-opp-cpufreq.config` e desligar os 3 `*_THERMAL`
até prova HW; aí `--strict-defconfig` passa e o teste
`test_strict_defconfig_currently_fails_closed` deve ser invertido.

## Integração sugerida
Copiar checker p/ `scripts/` e teste p/ `tests/` da worktree (junto do
existente `check-rodin-opp-cpufreq-disabled.sh`, que só cobre DTB+fragmento;
este cobre thermal+cooling+config+driver em fonte), doc p/ `docs/`.
Nenhum arquivo de kernel/DTS/config foi criado ou alterado.
