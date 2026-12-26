# Roadmap Linux 7.3 rodin (MT6899) — até 100%

Estado 2026-12-26: **28,42% offline (54/190 células), HW 0/190, NAO-FLASHABLE.**
Placar só sobe com prova (compilação/QEMU/HW), nunca com markdown/checker de papel.
Cada célula nova provada = +0,53%. Faltam 136 células.

## Regra de operação (Deivi, 2026-12-26)
- Mínimo 10 agentes ativos enquanto houver trabalho; pico inteligente até 50.
- Lane que acaba → repor na hora com contexto da próxima lacuna deste roadmap.
- Revisão/integração na main única a cada ~30 min, espaçada entre orquestradores.
- Vigia a cada 5 min: agente >2 min sem sinal cutucar, >10 min matar exec amplo e respawn estreito.
- A cada 1 h: colher erros/infos e melhorar a metodologia (este arquivo + AGENTS.md).
- Build pesado só no deivihome (NVMe, -j12, nice 10, 1 por vez). Nunca na VM.
- Sem branch remota nova: local/staging → integração → push main única.
- Status sempre com tabela + número de agentes. Sem spam no chat.

## Gates
| Gate | Critério | Estado |
|---|---|---|
| G0 inventário | HW/DTS/defconfig/patches inventariados | parcial (series/README stale) |
| G1 DT | dtc limpo, compatibles/bindings, 1 okay uart0 | em curso |
| G2 clocks/power/IOMMU | providers reais compilando e linkados | aberto |
| G3 drivers/firmware | probe fail-closed → funcional por subsistema | aberto |
| G4 userspace/térmica/OPP | rootfs, cooling real, cpufreq medido | aberto |
| G5 flash | OK explícito do Deivison | BLOQUEADO |

## Lacunas por subsistema (ordem de dependência)
1. **Base/build**: series 0001–0127 sem duplicado, defconfig fonte única round-trip,
   CI clang/lld fail-closed verde, build único main HEAD Image+DTB no deivihome,
   QEMU initramfs até `Run /init` reprodutível.
2. **Clocks**: clk-mt6899 completo (241 ids), apmixedsys PLL + HW-voter, pais/divisores.
3. **Pinctrl/EINT**: probe real, tabela esparsa 152 pins, conflitos GPIO143/144/145,
   ANTSEL×spi2, GPIO73×msdc1 decididos com evidência.
4. **Power**: SCPSYS bus-protection/EMI, MT6363 SPMI/regulator, MT6368 consumidores,
   charger MT6375, gauge, watchdog/RTC/suspend.
5. **IOMMU/SMI/APU**: providers, LARBs, apu_iommu cópia única.
6. **Display/touch**: DSI/DPHY executor, painéis O10 DSC timing extraído,
   Goodix GT9916R storm root-cause, FocalTech FT3683G discriminação. 0119–0122 BLOCKED.
7. **GPU/USB/câmera**: Mali providers/OPP, MTU3/xhci, seninf/camsys sensores reais.
8. **Conectividade**: connsys WiFi/BT providers, modem CCCI (HS1), NFC/eSE, fingerprint/TEE.
9. **Áudio/sensores/térmica**: AFE sem DL0, SCP/sensorhub, LVTS calibração + cooling real.
10. **Storage**: UFS/MMC disabled até prova; zero escrita sem OK.
11. **Placar**: decompor as 190 células, reauditar as 54, crédito só com prova nova.

## Definição de 100%
190/190 células com prova, HW provado subsistema a subsistema, gates G0–G4 fechados
e G5 autorizado pelo Deivison. Até lá: NAO-FLASHABLE.
