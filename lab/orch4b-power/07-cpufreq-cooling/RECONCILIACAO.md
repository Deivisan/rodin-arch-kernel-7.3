# Lane 07 — cpufreq-hw + thermal cooling (rodin MT6899, 7.3)

NAO-FLASHABLE · HW=0 · base `orch4-power2` cce2bc1 (somente leitura,
`git status` limpo ao fim) · sem push/branch/merge/flash/reboot/UFS/DL0.

## Fato medido na fonte

- **OPP de CPU: zero.** Vendor sem `operating-points-v2`/`opp-hz`/
  `opp-microvolt` p/ CPU (`mt6899-opp-cpufreq.dtsi`); `opp-table-*`
  vendor é mminfra/venc/vdec/cam/img/disp/vote. Frequência é do
  firmware: `mediatek,mt6899-cpufreq-hw` performance-controller
  @c0dd360 (3 domínios 0x120) + cpuhvfs + fdvfs + 4 syscons, **7/7
  disabled**; driver `mediatek-cpufreq-hw.c` (variant mt6899,
  PERF_STATE=freq kHz, latency 0x114) sem nenhum `*_cooling_register`.
- **Cooling: zero ligação.** Sem `cooling-maps`/`#cooling-cells`/
  `cooling-device` em código DTS mediatek (só comentários); vendor
  cooling-maps=0. LVTS `mediatek,mt6899-lvts` @10315000 disabled, sem
  driver/match nem células nvmem de calibração. 29 zonas LVTS ch0–28,
  trip 119000/2000 mC, polling 0, soc-max critical + 28 passive
  inertes. **Proteção térmica não existe hoje** — não fingir.
- **Defconfig diverge (29 violações no checker `--raw-defconfig`):**
  `CPUFREQ_DT=y ARM_MEDIATEK_CPUFREQ=y ARM_SCPI/SCMI_CPUFREQ=y
  ACPI_CPPC_CPUFREQ=m` (OPP/provider inexistentes),
  `CPU_THERMAL/DEVFREQ_THERMAL/CPU_IDLE_THERMAL=y` (cooling sem
  cooler), `THERMAL_GOV_POWER_ALLOCATOR/USER_SPACE/BANG_BANG=y
  THERMAL_EMULATION=y POWERCAP/DTPM/DTPM_CPU/DTPM_DEVFREQ=y
  MTK_THERMAL=m GENERIC_ADC_THERMAL=m`, governors
  userspace/powersave/ondemand/conservative =y; ausentes
  `ARM_MEDIATEK_CPUFREQ_HW/SCHEDUTIL/PM_OPP` (THERMAL/THERMAL_OF/
  STEP_WISE ausentes = default omitido pelo savedefconfig).

## Reconciliação (decisão desta lane)

Fragmentos anteriores divergiam: `rodin-73-opp-cpufreq.config`
correto mas mudo no thermal; lab power-thermal punha
`CPU_THERMAL=m/DEVFREQ_THERMAL=m/CPU_IDLE_THERMAL=y`; lab
thermal-lvts mantinha `=y` "inerte". **Rejeitado:** `=m` também
registra cooling-device quando a policy nasce — basta o flip do nó
cpufreq-hw p/ a armadilha acordar sem trip medido. Cooling-
registering = **OFF** até cooler portado + trip medido em HW + OK
do Deivison. Idem governors manuais/userspace e powercap/DTPM.

Entrega em `path-final/` (espelho de path da árvore):
- `arch/arm64/configs/rodin-73-cpufreq-cooling.config` — fragmento
  corrigido, 9 símbolos required explícitos + 23 forbidden off.
  Aplicar via merge_config.sh + olddefconfig na árvore pinada;
  nunca editar savedefconfig na mão. **Não aplicado aqui.**
- `scripts/check-rodin-cpufreq-cooling.py` — fail-closed:
  OPP/power-model inventado (incl. `sustainable-power`,
  `dynamic-power-coefficient`), cooling-map resolvido por label
  (dangling / sem `#cooling-cells` / target disabled / não-provado
  — mensagens distintas; `PROVEN_COOLERS={}` vazio, mapa
  sintaticamente perfeito ainda reprova), `#cooling-cells`
  anunciado sozinho reprova, 7/7 disabled, LVTS disabled, 29 zonas
  exatas, driver sem cooling, config explícita/duplicada/merge.
  Modos: `--fragment`, `--fragment+--defconfig` (efetiva PASS +
  INFO das 30 divergências corrigidas), `--raw-defconfig` (FAIL).

## Provas

- Merge defconfig+fragmento: **PASS**, 30 divergências listadas.
- Raw defconfig: **FAIL rc=1**, 29 violações nomeadas.
- `tests/test_cpufreq_cooling.py`: **19/19 OK** (timeout 60; 9,3s) —
  mutações: OPP, opp-hz/uV, sustainable-power, cooling-map
  dangling/disabled/perfeito-mas-não-provado, #cooling-cells solo,
  cooling no driver, performance-domains, flip okay, drift de trip,
  CPU_THERMAL=m, HW=y, símbolo ausente/duplicado, root ausente.
- Checker pré-existente lab thermal-cpufreq: PASS / strict FAIL
  (consistente; este lane supersede no cooling =m e no merge).

## Gaps (não inventados)

Sem prova HW: interface PERF_STATE/FDVFS magic 0xABCD0001, LVTS +
calibração efuse, qualquer trip/cooler real, zonas de placa
(tboard/consys/PMIC), `ENERGY_MODEL=y` vazio (intocado, outra lane),
round-trip Kconfig do fragmento (símbolos podem cair em
olddefconfig se depends não fecharem na árvore pinada — conferir
na maquina de build local antes de integrar), cpuhvfs 4 reg × 3 reg-names
(vendor, mantido verbatim). Destravar = medir em HW com OK +
atualizar `PROVEN_COOLERS`/checker/teste no mesmo commit.
