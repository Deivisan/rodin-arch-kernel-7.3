# Ledger GPS/connsys — driver parcial (coord4, lane 08-gps)

NAO-FLASHABLE, HW=0. Sem crédito de célula: isto é esqueleto/parser
disabled, não prova de hardware.

| Peça | Estado | Arquivo |
|---|---|---|
| Combo connsys (dono power/clock) | disabled, probe recusa | `drivers/misc/mediatek/connectivity/mtk-connsys-mt6899.c` (não tocado) |
| Parser NMEA | puro, offline, off | `drivers/gnss/rodin-connsys-nmea.*` (não tocado) |
| Gate GPS fail-closed | novo, constantes 0, probe chama e devolve `-EPERM` | `drivers/gnss/rodin-gps-gate.h`, `rodin-gps-driver.c` |
| Parser mensagens internas start/stop/assistência | novo, teto 64 B, CRC16, ranges, fuzz host | `drivers/gnss/rodin-gps-gate.c` |
| Start/stop/assistência | `-EPERM` por construção, sem caminho de sucesso | `rodin_gps_start/stop/assist()` |
| Nó/compatible GPS | inexistente de propósito (GPS vive no consys disabled) | — |
| Config | `# CONFIG_RODIN_GPS_GATE is not set` | `arch/arm64/configs/rodin-73-gps-gate.config` |

Falta para qualquer flip (tudo com prova de HW + OK nomeado):
provider combo medido, firmware/transporte medidos, nó DTS real e
dono único de power/clock. Até lá o gate nega tudo.
