# w4-73-wifi4 — segurança e mobilidade Wi-Fi no 7.3 (rodin/MT6899)

Owns: `lab/swarm/w4-73-wifi4/**`, `docs/swarm/w4-73-wifi4.md`,
`tests/test_swarm_w4_73_wifi4.py`.

**NAO-FLASHABLE, HW0/offline.** Nenhum rádio, scan, connect, roam, uso
de credencial, carga de módulo/firmware, flash, reboot, UFS ou DL0.
`authorizes=false` em todo veredito, inclusive PASS. Sem push a partir
desta staging.

## Relação com w1/w2/w3

A w1 fixou as etapas 0–7 do port; a w2 fechou o desenho do
`wlan_drv_gen4m_6899` (core empacotado, configs OS3 pinadas,
`regulatory.db` assinado, ordem de carga com LBAT); a w3 desenhou o
contrato de runtime (estados, coexistência, power, recovery). Esta
lane w4 trata do eixo seguinte — **segurança e mobilidade**: com que
autenticação a station pode associar, onde a credencial mora, como ela
migra entre APs e em que banda/PHY/largura, sem vazar identidade no
scan. Dependência dura no checker: qualquer gate G1–G4 só passa com
`prerequisite.closure_status=complete-offline` da w3 (com evidência).
Hoje o runtime segue `blocked-runtime`, logo nada aqui pode se
declarar validado — é contrato a satisfazer, não evidência.

## Autenticação e PMF (G1)

Conjunto exato de 9 modos. Invariantes que valem já no desenho honesto,
com todos os gates pendentes:

- Legado `open`/`wep`/`tkip` só `forbidden-design` — sair disso
  reprova sempre, não é decisão pendente.
- `wpa3-sae`, `wpa3-enterprise` e `owe` allowed/verified exigem
  `pmf=required-design` (802.11w); `wpa2-wpa3-transition` allowed
  exige PMF ao menos optional **e** `downgrade_protection=required`
  (transition é o vetor clássico de downgrade).
- Enterprise allowed exige EAP seguro decidido (`tls-only` ou
  `ttls-peap-ca-validated`) e `ca_validation=required`;
  `insecure-design`, CA desligada, anti-downgrade desligado e
  `wps=enabled-design` reprovam sempre.
- G1 pass exige WPA2-PSK e WPA3-SAE allowed/verified (≥1 verified),
  PMF required, WPS disabled, enterprise decidido (forbidden ou
  allowed, nunca unknown) e evidência.

## Credenciais e supplicant (G2)

Supplicant (`wpa-supplicant`/`iwd`) e manager (NetworkManager/
systemd-networkd/none) nascem `unknown` — escolher é decisão offline
futura, não chute. Invariantes: `psk_in_manifest=false` exato,
`storage=plaintext-design`, `passphrase_policy=disabled` e
`cert_storage=insecure-ignore` reprovam sempre. G2 pass exige
supplicant+manager decididos, storage keyring/encrypted-file,
política de passphrase required, cert storage decidido e seção
verified com evidência. Nenhum SSID/PSK/identidade EAP/certificado
entra no manifesto (chaves proibidas, rejeitadas sem ecoar o valor).

## Roaming e banda/PHY (G3)

- **Roaming:** 802.11r/k/v nascem `unknown`. Feature enabled exige
  histerese `required` e trigger decidido que não seja timer-only
  (ping-pong entre APs); 802.11r e 802.11v enabled exigem 802.11k
  enabled (lista de vizinhos) e 802.11r exige PMF required. Limiar de
  RSSI inventado é chave proibida (`roam_threshold_dbm`).
- **Banda/PHY:** bandas `2.4ghz`/`5ghz`/`6ghz` e PHY `ht`/`vht`/`he`/
  `eht` em conjunto exato, todos `unknown` hoje — capacidade de
  6 GHz/HE/EHT **não** é afirmada sem inventário offline. Largura só
  com o que a sustenta no desenho: 320 MHz exige EHT+6 GHz, 160 exige
  HE/EHT, 80 exige VHT/HE/EHT; declarar largura sobre PHY unknown é
  claim inventado e reprova. DFS enabled exige 5 GHz allowed/verified
  e G3 pass; preferência de banda exige a banda correspondente.
- G3 pass exige roaming, bandas, PHY, largura, DFS e preferência
  todos decididos (nenhum `unknown`) com evidência das duas seções.
  No desenho completo sintético, 6 GHz/EHT são decididos como
  `forbidden-design` — decidir contra também fecha o gate, sem
  inventar capacidade.

## Privacidade de scan (G4)

`probe_mac_randomization=disabled`, `directed_probes=unrestricted` e
`scan_throttle=disabled` reprovam sempre. Throttle required exige
`max_scan_interval_s` inteiro em 10..3600 (bool/0/86400 reprovam).
`bssid_pinning=allowed` é incompatível com roaming enabled. G4 pass
exige probe randomization required, probes broadcast/hidden-only,
throttle required com intervalo, pinning forbidden e seção verified.

## Gates e estado honesto

G0 security-inventory · G1 auth-pmf-policy · G2 credential-supplicant ·
G3 roaming-band-policy · G4 scan-privacy · G5 flash-authorization
(nunca passa offline). Gates monotônicos: pass após pending/blocked
reprova; pass exige evidência `rc=0` + sha256 + ref relativa.
`offline_percent` recalculado de G0–G4; `hw_percent` sempre 0.

Manifesto atual (`manifest.json`): só G0 passa — `offline_percent=20`,
G1 pending, G2 blocked, G3–G4 pending, G5 blocked. Não é Wi-Fi
funcionando no 7.3; o placar HW não move.

## Checker fail-closed

`check_wifi4.py` + fixtures geradas por `gen_fixtures.py` (2 PASS —
desenho honesto e desenho completo sintético — e negativos um por
regra): `flashable`/`authorizes`/`executes` não-false (incl. `"false"`
e `0`), veredito flashable, trava sem `connect`, kernel 6.6, chave
desconhecida, G5 pass, gate pulado, evidência sem rc ou com path
absoluto, G1–G4 sem fecho w3, legado allowed/unknown, modo
ausente/inventado/duplicado, WPA3/OWE sem PMF, transition sem
anti-downgrade, enterprise sem CA/EAP, WPS/EAP-inseguro/CA-off,
verified sem o gate, storage plaintext, PSK no manifesto, roaming sem
histerese/timer-only, 802.11r sem 802.11k/PMF, 802.11v sem 802.11k,
largura 320/160/80 sem PHY/banda, DFS/preferência sem banda, banda
ausente/verified sem G3, probe sem randomização, directed probes
irrestrito, throttle sem intervalo ou intervalo bool/0/acima do teto,
BSSID pinning com roaming, score inflado/bool, `hw_percent≠0`,
SSID/PSK/MAC/limiar-RSSI/`country_code`/tx-power no manifesto
(rejeita sem ecoar o valor). Tipos estritos: bool ≠ int.

## Próximos passos (ordem)

1. Fechar w2→w3 (core empacotado, regdb assinado, runtime) — sem isso
   G1–G4 desta lane ficam travados por construção.
2. Decidir PMF/WPS/EAP/anti-downgrade e o par supplicant+manager a
   partir de fonte offline (G1/G2), sem credencial real em manifesto.
3. Inventariar banda/PHY reais do gen4m_6899 offline antes de decidir
   6 GHz/HE/EHT/largura/DFS e o desenho de roaming r/k/v (G3);
   fechar privacidade de scan (G4).
4. Janela HW futura só com OK explícito do Deivison; esta lane não
   autoriza RF, scan, connect, roam, credencial nem flash.

## Verificação

```sh
python3 lab/swarm/w4-73-wifi4/check_wifi4.py            # PASS_OFFLINE gates=1/5
python3 lab/swarm/w4-73-wifi4/check_wifi4.py --fixtures # todas ok
python3 -m unittest tests.test_swarm_w4_73_wifi4        # ≥12 testes
```

Signed-off-by: Deivinho (Muse) <deivinho@muse.ai>
