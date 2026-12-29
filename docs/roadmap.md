# Roadmap Linux 7.3 rodin (MT6899) — até 100%

Estado 2026-12-27: **85,26% offline (162/190 células), HW 0/190, NAO-FLASHABLE @04c4667** (placar real offline auditado @04c4667, CI 7/7 no mesmo SHA, teto defensável 166/190 @04c4667 (87,37% @04c4667; 169/190 não ratificado) — ver README e [GATES-E-PLACAR.md](GATES-E-PLACAR.md)).
Placar só sobe com prova (compilação/QEMU/HW), nunca com markdown/checker de papel.
Cada célula nova provada = +0,53% sobre 190. Faltam 28 células para 190/190 @04c4667.

## Como uma célula ganha crédito (anti-inflação)
- Crédito exige artefato verificável na main: objeto compilado, DTB via dtc,
  log QEMU reproduzível ou prova em hardware registrada. Lane, relatório,
  checker, manifesto e markdown **não** creditam célula nenhuma.
- Célula já creditada é reaudável: se a prova não reproduz no HEAD, a célula
  volta para "faltam" e o placar desce. Placar honesto vale mais que placar alto.
- Flip de `status = "okay"` sem provider real compilando e linkado é regressão,
  não progresso: tudo segue disabled até provider+prova.
- Quem integra atualiza este arquivo no mesmo commit que traz a prova, com o
  número novo conferido por `scripts/check-rodin-roadmap.py`.

## Regra de operação (Deivi, 2026-12-26)
- Mínimo 10 agentes ativos enquanto houver trabalho; pico inteligente até 50.
- Lane que acaba → repor na hora com contexto da próxima lacuna deste roadmap.
- Revisão/integração na main única a cada ~30 min, espaçada entre orquestradores.
- Vigia a cada 5 min: agente >2 min sem sinal cutucar, >10 min matar exec amplo e respawn estreito.
- A cada 1 h: colher erros/infos e melhorar a metodologia (este arquivo + AGENTS.md).
- Build pesado só na máquina local de build (NVMe, -j12, nice 10, 1 por vez). Nunca na VM.
- Sem branch remota nova: local/staging → integração → push main única.
- Status sempre com tabela + número de agentes. Sem spam no chat.

## Gates
| Gate | Critério de saída | Estado |
|---|---|---|
| G0 inventário | HW/DTS/defconfig/patches inventariados, series sem duplicado nem stale | parcial (series/README stale) |
| G1 DT | dtc limpo, compatibles/bindings, 1 okay uart0, resto disabled provado | em curso |
| G2 clocks/power/IOMMU | providers reais compilando e linkados, consumidores resolvidos | aberto |
| G3 drivers/firmware | probe fail-closed → funcional por subsistema, um flip por vez | aberto |
| G4 userspace/térmica/OPP | rootfs, cooling real, cpufreq medido | aberto |
| G5 flash | OK explícito do Deivison, HW provado subsistema a subsistema | BLOQUEADO |

Gate só fecha com a prova do critério no HEAD da main; gate fechado que
regride reabre no mesmo commit que detectar a regressão.

## Lacunas por subsistema (ordem de dependência)
1. **Base/build**: series 0001–0127 sem duplicado, defconfig fonte única round-trip,
   CI clang/lld fail-closed verde, build único main HEAD Image+DTB na máquina local de build,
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
11. **Placar**: decompor as 190 células, reauditar as 162 @04c4667, crédito só com prova nova.

Ordem é dependência, não fila rígida: lacuna sem provider da anterior pode
avançar em modo fail-closed (disabled + checker), mas não ganha crédito de
funcional nem flip antes do provider.

## Travas duras (valem até o G5)
- Zero flash/reboot/fastboot/troca de slot/escrita em UFS/GPT/partições,
  zero playback DL0/FS19xx e zero enroll sem OK explícito do Deivison.
- Nenhuma lane, checker ou documento autoriza o que a trava proíbe; em
  conflito entre texto e trava, a trava vence e o texto é corrigido.
- Segredo, IP privado e caminho-home nunca entram no diff.

## Definição de 100%
190/190 células com prova, HW provado subsistema a subsistema, gates G0–G4 fechados
e G5 autorizado pelo Deivison. Até lá: NAO-FLASHABLE.
