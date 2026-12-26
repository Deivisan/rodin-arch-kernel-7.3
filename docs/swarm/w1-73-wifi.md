# w1-73-wifi — Wi-Fi/BT no kernel 7.3: matriz de port (rodin/MT6899)

Owns: `lab/swarm/w1-73-wifi/**`, `docs/swarm/w1-73-wifi.md`,
`tests/test_swarm_w1_73_wifi.py`.

**NAO-FLASHABLE, HW0/offline.** Nenhum rádio, scan, flash, reboot, UFS
ou DL0. `authorizes=false` em todo veredito, inclusive PASS.

## Estado honesto

No 6.6.166 o Wi-Fi já provou `wlan0/phy0`, scan 2,4+5 GHz, associação
5 GHz e DHCP/DNS/HTTPS, e o BT provou `hci0`+scan (lane w4-66-wifi).
**Isso não transfere para o 7.3**: o 7.3 segue sem driver consys, e
esta lane não identificou o chip connsys nem a fonte primária
(DTS/headers vendor) — portanto o manifesto atual
(`lab/swarm/w1-73-wifi/modelo.json`) é `BLOCKED_INVENTARIO`, e é assim
que ele deve ficar até a fonte primária ser lida. Chip por analogia
com outro SoC é proibido pelo checker (`desconhecido`/vazio bloqueia).

## Matriz etapa × gate (0–7, monotônica)

Em `matriz.json`. Resumo: 0 inventário (chip+fonte primária) → 1 DT
(nó+compat) → 2 power/clocks/resets/reguladores → 3 firmware
(carrega + sha256 do blob) → 4 phy/`wlanN` → 5 scan 2,4+5 GHz
(contagem, sem SSID/BSSID) → 6 associação+DHCP+DNS → 7 carga +
coexistência BT com zero desconexão. Etapa N só conta com evidência
de 0..N; pular etapa = `BLOCKED_EVIDENCIA_AUSENTE`. Etapas ≥4 são
fatos de hardware: manifesto offline que as reivindica =
`FAIL_INCOERENTE`, e hardware sem OK explícito do Deivison =
`REJECTED_UNSAFE`. `pronto_wifi` só é `True` na etapa 7 completa;
`PASS_OFFLINE` numa etapa menor significa só "manifesto coerente".
Placar não move antes da etapa 7.

## Checker fail-closed

`w1_73_wifi_checker.py` + 21 fixtures (2 PASS sintéticos — etapa 0 e
etapa 7 — e 19 negativos): chip desconhecido, etapa pulada, scan sem
5 GHz, sha256 curto, zero redes, desconexão na carga, throughput
`"false"`/negativo/NaN, bool no lugar de int, etapa bool/string,
`flashable`/`authorizes` true, HW sem OK, SSID/IP real/MAC no
manifesto (rejeita sem ecoar o valor; IP só RFC 5737), kernel 6.6
disfarçado, manifesto vazio. Números dos PASS são sintéticos, não
medição do rodin.

## Próximos passos (ordem)

1. Ler fonte primária vendor (DTS/headers do rodin) e fechar a etapa
   0 com chip + referência exata — sem isso, nada anda.
2. Mapear o que existe upstream/mainline p/ esse chip (driver,
   firmware, calibração/NVRAM) e o que é só vendor.
3. DT + sequência de power do connsys em mini-build offline
   (dtc/checkpatch), ainda sem hardware.
4. Janela HW futura só com OK explícito do Deivison, capturando as
   etapas 4–7 sanitizadas (contagens/booleanos, nunca SSID/BSSID/MAC)
   e rodando este checker sobre o resumo.

Riscos registrados na matriz: firmware/calibração vendor sem caminho
mainline conhecido, provisionamento de MAC (nunca commitar MAC real),
regdomain não presumido.

## Verificação

```sh
python3 lab/swarm/w1-73-wifi/w1_73_wifi_checker.py   # 21/21 + modelo BLOCKED
python3 -m unittest tests.test_swarm_w1_73_wifi     # 7 testes
```
