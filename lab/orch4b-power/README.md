# orch4b power/thermal (orquestrador 4/5, rodada 2)

Base: main cce2bc1. Local apenas, sem branch remota/push. NAO-FLASHABLE, HW=0.

Lanes: 01 defconfig-purge, 02 mt6363 (PMIC principal, nao sub), 03 lvts,
05 rail-consumers, 06 charger-compile (objeto provado na maquina de build local),
07 cpufreq-cooling, 08 watchdog-suspend. Lane 04 EMI bus-prot falhou
por rate-limit 429 da inferencia, sem retry; frente segue aberta.

Integracao nesta worktree: defconfig purgado (01) + guards watchdog/RTC/
suspend OFF (08, 48 simbolos), fragmentos power/lvts/cpufreq-cooling,
mt6363 DTS disabled incluido, LVTS fail-closed, checkers/testes 01/02/03/05,
docs/power. Conflitos reconciliados: watchdog OFF vence checker 01;
THERMAL_GOV_STEP_WISE/NETLINK passivos permitidos (sem cooler nao atuam).
Testes integrados: 41 OK (2 skipped). Testes lab 07/08 assumem arvore
pre-integracao e falham 2 cada contra a arvore integrada; 06 lab 17/17 OK.
Pendente: olddefconfig/savedefconfig round-trip na maquina de build local, dtc da arvore
integrada, lane 04 EMI, flip qualquer so com prova HW + OK do Deivison.
