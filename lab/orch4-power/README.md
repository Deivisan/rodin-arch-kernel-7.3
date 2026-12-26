# Orquestrador 4/5 — power/thermal/charger (local, NAO-FLASHABLE, HW=0)

Base: consolidada local `e2325e3`, branch local `orq4-power-local`.
8 lanes em staging próprio, integradas aqui sem push/merge. Cada subpasta
tem `STAGING.md` com paths, sha256 e provas.

## Lanes
- `thermal-lvts/` — LVTS disabled sem driver: 29 zonas inertes, sem guarda térmica; `THERMAL_EMULATION=y`+`GOV_USER_SPACE=y` são blockers de flip.
- `charger-mt6375/` — esqueleto fail-closed novo, probe `-ENODEV`, zero atuação.
- `gauge-chargepump/` — DTS correto, mas defconfig com `CHARGER_BQ25980=y` contradiz fragmento.
- `regulator-rails/` — MT6368 23 rails, 21 sem consumidor; MT6363 inteiro ausente.
- `scpsys-busprot/` — 62 steps vendor mapeados; blocker EMI nemi/semi sem bloco upstream.
- `thermal-cpufreq/` — zero OPP/cooling; defconfig diverge (`CPUFREQ_DT=y` etc.).
- `power-config/` — 94 achados config (40 perigosos), fragmento corrigido proposto.
- `watchdog-suspend/` — watchdog só travado por DT disabled; RTC sem wake; suspend sem prova.

## Blockers antes de qualquer flip `okay`
1. Remover atuação do defconfig (`CHARGER_BQ25980=y`, thermal emulation/user-space, cpufreq-dt).
2. Providers reais: MT6363, LVTS driver+calibração, bus-protection EMI, consumidores de rails.
3. Prova HW + OK explícito do Deivison. Placar não move com este lote.
