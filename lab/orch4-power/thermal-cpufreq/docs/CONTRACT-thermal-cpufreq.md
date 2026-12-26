# Contrato thermal-throttling / cpufreq — rodin MT6899, Linux 7.3

NAO-FLASHABLE · HW=0 · base `orch4-power` e2325e3 (orq4-power-local).
Sem push/merge, sem editar worktree nesta lane. Prova = fonte, não HW.

## Auditoria (o que existe)

| Peça | Estado medido na fonte |
|---|---|
| OPP CPU | **Zero.** Vendor não tem `operating-points-v2`/`opp-hz`/`opp-microvolt` p/ CPU; `opp-table-*` vendor é mminfra/venc/vdec/cam/img/disp/vote, não copiado. Nenhum DTS/DTSI mediatek tem OPP em código (só comentários). |
| cpufreq-hw | `mediatek,mt6899-cpufreq-hw` performance-controller@c0dd360, 3 domínios 0x120, + cpuhvfs (`mediatek,cpufreq-hybrid`), fdvfs, 4 syscons — **7/7 `status="disabled"`** em `mt6899-opp-cpufreq.dtsi`. Driver `drivers/cpufreq/mediatek-cpufreq-hw.c` sem registro de cooling. CPUs sem `performance-domains` (mapa L/M/B→0/1/2 só em comentário). |
| Config fragmento | `rodin-73-opp-cpufreq.config`: `ARM_MEDIATEK_CPUFREQ_HW=m`, `CPUFREQ_DT`/`ARM_MEDIATEK_CPUFREQ` off. Correto. |
| Thermal zones | **29 zonas** LVTS canais 0–28 (`soc-max`, cpu-little×4, cpu-medium×6, cpu-big×2, cpu-dsu×4, soc-top×4, soc-bot×4, apu-a0, gpu×3), todas trip **119000 mC / histerese 2000 mC**, polling 0, `soc-max` critical, 28 passive. |
| Cooling | **Zero ligação:** sem `cooling-maps`, sem `#cooling-cells`, sem cooling-device em código (vendor ships cooling-maps=0, medido no DT 6.6 vivo segundo comentário). Passive sem mapa = inerte. |
| Sensor LVTS | `thermal-sensor@10315000`, `mediatek,mt6899-lvts`, **disabled**; sem driver em `drivers/` (sem `drivers/thermal/`), sem células nvmem de calibração descritas. Zonas de placa (tboard/consys/PMIC) não descritas. |
| ⚠️ `rodin_defconfig` | **Diverge do contrato:** `CPUFREQ_DT=y`, `ARM_MEDIATEK_CPUFREQ=y`, sem `ARM_MEDIATEK_CPUFREQ_HW`, `CPU_THERMAL=y`, `DEVFREQ_THERMAL=y`, `CPU_IDLE_THERMAL=y`, `MTK_THERMAL=m`, `MTK_LVTS_THERMAL=m`. Se esse defconfig for usado como está, compila caminho OPP inexistente + cooling sem cooler provado. Não corrigido aqui (lane sem editar worktree) — checker `--strict-defconfig` falha fechado até corrigir. |

## Contrato (fail-closed até prova HW + OK explícito do Deivison)

1. **Zero tabela OPP inventada** — qualquer `operating-points*`, `opp-hz`,
   `opp-microvolt`, `opp-table-*` em DTS/DTSI mediatek = FAIL. Hz/uV
   chutado pode over-voltar o SoC; frequência é do firmware cpufreq-hw.
2. **Nenhum cooling ligado sem prova** — `cooling-maps`, `#cooling-cells`,
   `cooling-device`, registro `*_cooling_register` no driver = FAIL.
   Ligar exige: cooler real portado + trip medido em HW + OK.
3. cpufreq-hw/cpuhvfs/fdvfs/syscons e LVTS **disabled**; `performance-domains`
   nas CPUs só junto com provider provado.
4. Zonas/trips exatamente vendor (29, 119000/2000, polling 0, 1 critical);
   drift = FAIL (não "melhorar" trip sem medição).
5. Config: `CPUFREQ_DT`/`ARM_MEDIATEK_CPUFREQ` off, `ARM_MEDIATEK_CPUFREQ_HW=m`;
   em modo strict, idem no defconfig + `CPU/DEVFREQ/CPU_IDLE_THERMAL` off.

## Como destravar (futuro, fora desta lane)
Medir interface cpufreq-hw/FDVFS magic 0xABCD0001 e LVTS+calibração em HW
com OK do Deivison → só então `status="okay"`, `performance-domains`,
cooling-map com trip medido, e atualizar checker+teste no mesmo commit.
