# w3-73-wifi3 — ciclo de vida Wi-Fi no 7.3 (rodin/MT6899)

Owns: `lab/swarm/w3-73-wifi3/**`, `docs/swarm/w3-73-wifi3.md`,
`tests/test_swarm_w3_73_wifi3.py`.

**NAO-FLASHABLE, HW0/offline.** Nenhum rádio, scan, connect, carga de
módulo/firmware, flash, reboot, UFS ou DL0. `authorizes=false` em todo
veredito, inclusive PASS. Sem push a partir desta staging.

## Relação com w1/w2

A w1 fixou as etapas 0–7 do port; a w2 fechou o desenho do
`wlan_drv_gen4m_6899` (core empacotado, configs OS3 pinadas,
`regulatory.db` assinado, ordem de carga com LBAT). Esta lane w3 trata
do eixo seguinte — o **contrato de runtime** que só faz sentido sobre
aquele fecho: como a interface nasce, sobe, escaneia, associa, suspende,
recupera de crash de firmware e morre, e como isso coexiste com o BT.
Dependência dura no checker: qualquer gate de runtime (G1–G4) só passa
com `prerequisite.closure_status=complete-offline` da w2 (com evidência).
Hoje o fecho segue `blocked-core`, logo o desenho de runtime não pode
se declarar validado — é contrato a satisfazer, não evidência.

## Máquina de estados (21 transições, conjunto exato)

Estados: `absent → probed-off → rfkill-blocked → idle-down → idle-up →
scanning/associating → connected`, mais `suspended`, `recovering` e
`failed-closed`. Invariantes que o checker impõe por conjunto exato
(faltar ou sobrar transição reprova):

- Estado atual offline só pode ser sem RF: `absent`, `probed-off` ou
  `rfkill-blocked`. Declarar `connected`/`scanning` hoje é claim falso.
- `connected` só via `associating` (`assoc-success`); sem atalho
  `idle-down → connected`.
- Guards: sair do rfkill, escanear e associar exigem `regdb-signed`;
  `interface-up` exige `lbat-ok` (gate LBAT da w2); probe e
  `recovery-ok` exigem `closure-complete`.
- `resume` cai em `idle-down`, nunca direto em `connected` —
  reassociação é obrigatória; manter conexão em suspend só pelo caminho
  WoWLAN decidido (`connected → suspended` com guard `wowlan-decided`).
- Crash de firmware (`idle-up`/`connected → recovering`) volta para
  `idle-down` ou `failed-closed`, nunca para `connected`;
  `failed-closed` só sai por `remove`. Sem self-loop (retry de recovery
  é contador limitado, não transição).

## Coexistência, power, modos e recuperação

- **Coexistência:** `bt_drv_6899` é o par conhecido; antena
  compartilhada é `unknown` hoje — se `shared`, arbitragem é
  obrigatoriamente `required`; `verified-offline` com qualquer
  `unknown` reprova.
- **Power:** `suspend_policy`/`wowlan`/`runtime_pm` nascem
  undecided/unknown. WoWLAN `enabled-design` exige
  `keep-connected-wowlan`, ≥1 wake source conhecida e G2 pass;
  `keep-connected` sem WoWLAN é incoerente e reprova.
- **Interfaces/modos:** desenho fixa `wlan0` station/managed,
  `wlan1` ap, `mon0` monitor, `p2p0` p2p. Monitor nunca
  enabled/verified nesta lane (privacidade); AP enabled exige
  `country_status=official-regdb`, decisão DFS e G3 pass — sem código
  de país inventado no manifesto (`country_code` é chave proibida).
  G3 pass exige station `verified-offline`, AP/P2P decididos
  (disabled ou verified, não unknown) e `mac_randomization`
  `required-design`.
- **Recuperação:** `fw_crash_action` undecided hoje; `auto-reload`
  exige `max_attempts` inteiro limitado (1–3; −1/99/bool reprovam);
  coredump só `disabled-design` ou `redacted-design` para verificar.
- **Observabilidade:** `redact_ssid/mac/psk=true` é invariante, não
  opção — qualquer outro valor reprova sempre, em qualquer gate.

## Gates e estado honesto

G0 lifecycle-inventory · G1 state-machine · G2 coexistence-power ·
G3 regulatory-interface · G4 recovery-observability ·
G5 flash-authorization (nunca passa offline). Gates monotônicos: pass
após pending/blocked reprova; pass exige evidência `rc=0` + sha256 +
ref relativa. `offline_percent` recalculado de G0–G4; `hw_percent`
sempre 0.

Manifesto atual (`manifest.json`): só G0 passa — `offline_percent=20`,
G1 pending (transições desenhadas, fecho w2 aberto), G2 blocked
(coexistência/power unknown), G3–G4 pending, G5 blocked. Não é Wi-Fi
funcionando no 7.3; o placar HW não move.

## Checker fail-closed

`check_wifi3.py` + fixtures geradas por `gen_fixtures.py` (2 PASS —
desenho honesto e desenho completo sintético — e negativos um por
regra): `flashable`/`authorizes`/`executes` não-false (incl. `"false"`
e `0`), veredito flashable, trava sem `scan`, kernel 6.6, chave
desconhecida, G5 pass, gate pulado, evidência sem rc ou com path
absoluto, gate de runtime sem fecho w2, estado atual com RF,
transição ausente/extra/duplicada/self-loop, guard removido, interface
ausente/inventada, monitor enabled, AP sem regdb, station verified sem
G3, antena compartilhada sem arbitragem, WoWLAN sem wake source/G2,
wake source desconhecida, G2/G3/G4 pass com seção unknown, retry
infinito/acima do teto/bool, auto-reload sem limite, log sem redação,
score inflado/bool, `hw_percent≠0`, SSID/MAC/`country_code`/tx-power
no manifesto (rejeita sem ecoar o valor). Tipos estritos: bool ≠ int.

## Próximos passos (ordem)

1. Fechar a w2 (core empacotado, sha das configs, regdb assinado) —
   sem isso G1–G4 desta lane ficam travados por construção.
2. Decidir coexistência (antena/arbitragem) e power (suspend/WoWLAN/
   runtime-PM) a partir de fonte offline, não de chute (G2).
3. Decidir AP/P2P/DFS e randomização de MAC no desenho (G3); recovery
   fail-closed vs auto-reload limitado + coredump (G4).
4. Janela HW futura só com OK explícito do Deivison; esta lane não
   autoriza RF, scan, connect, carga de firmware nem flash.

## Verificação

```sh
python3 lab/swarm/w3-73-wifi3/check_wifi3.py            # PASS_OFFLINE gates=1/5
python3 lab/swarm/w3-73-wifi3/check_wifi3.py --fixtures # todas ok
python3 -m unittest tests.test_swarm_w3_73_wifi3        # ≥12 testes
```

Signed-off-by: Deivinho (Muse) <deivinho@muse.ai>
