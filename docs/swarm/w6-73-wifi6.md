# w6-73-wifi6 — contrato L3 Wi-Fi no 7.3 (rodin/MT6899)

Owns: `lab/swarm/w6-73-wifi6/**`, `docs/swarm/w6-73-wifi6.md`,
`tests/test_swarm_w6_73_wifi6.py`.

**NAO-FLASHABLE, HW0/offline.** Nenhum lease DHCP, consulta DNS,
mudança de rota/sysctl, rádio, scan, connect, carga de
módulo/firmware, flash, reboot, UFS ou DL0. `authorizes=false` em
todo veredito, inclusive PASS. Sem push a partir desta staging.

## Relação com w1–w5

A w1 fixou as etapas 0–7 do port; a w2 fechou o desenho do
`wlan_drv_gen4m_6899` (core empacotado, configs OS3 pinadas,
`regulatory.db` assinado, ordem de carga com LBAT); a w3 desenhou o
contrato de runtime (estados, coexistência, power, recovery); a w4
tratou de segurança e mobilidade L2 (autenticação/PMF, credenciais,
roaming, banda/PHY, privacidade de scan); a w5 tratou do datapath
(QoS/WMM, offload/agregação, filas/AQL, métricas). Esta lane w6 trata
do eixo seguinte — **L3**: como a station ganha endereço, resolve
nomes, aceita (ou não) rota anunciada e falha sem inventar endereço
nem vazar identidade. Dependência dura no checker: qualquer gate
G1–G4 só passa com `prerequisite.closure_status=complete-offline` da
w5 (com evidência). Hoje o datapath segue `blocked-datapath`, logo
nada aqui pode se declarar validado — é contrato a satisfazer, não
evidência, e nenhum endereço/servidor/hostname é afirmado.

## Endereçamento (G1)

Conjunto exato de modos: `dhcpv4`, `slaac`, `dhcpv6-stateful`,
`static-manual`, `link-local` — todos `unknown` hoje, exceto
`static-manual`, que só pode ser `forbidden-design`: endereço estático
exigiria o endereço no manifesto (chave proibida) e provisionamento
fora do escopo. Invariantes já no desenho honesto:
`ipv6_privacy=disabled-design` e `dad=disabled-design` reprovam
sempre (endereço global rastreável / conflito silencioso não são
decisão pendente). IPv6 global enabled (SLAAC ou DHCPv6) exige
privacy extensions e DAD `required`; `optimistic_dad` enabled exige
DAD required. G1 pass exige modos decididos, `dhcpv4` e `link-local`
enabled/verified, ≥1 verified, privacy+DAD required e seção verified
com evidência. No sintético, DHCPv6 é decidido contra
(`disabled-design`) — decidir contra também fecha, sem inventar
capacidade do gen4m.

## Resolver/DNS (G2)

`dns_source=manual-design` reprova sempre (servidor manual entraria
no manifesto); `dnssec=disabled`, `captive_probe=unrestricted` e
`hostname_disclosure=allowed` idem — validação desligada, probe que
faz fingerprint e hostname vazado no lease/probe não são opções.
DNS cifrado (DoT/DoH) exige DNSSEC required e fonte de rede decidida:
canal cifrado não substitui validação. Fonte só-RA exige SLAAC
enabled. `redact_search_domains=true` é invariante. G2 pass exige
fonte decidida, DNSSEC required, DNS cifrado decidido, captive
privacy-bounded ou disabled, hostname forbidden e seção verified.

## Rotas e RA (G3)

Station não é roteador: `forwarding=enabled-design` reprova sempre.
`prefix_change=ignore-design` (rota morta silenciosa) e
`rp_filter=disabled-design` idem. Coerência SLAAC↔RA nos dois
sentidos: SLAAC enabled exige `accept_ra=required`; `accept_ra`
required sem IPv6 global enabled é claim solto e reprova.
`default_route_metric` é null ou inteiro 0–10000 (bool/negativo/acima
do teto reprovam); multipath enabled exige métrica inteira e
`rp_filter=loose` (strict descarta o caminho assimétrico). G3 pass
exige forwarding forbidden, métrica inteira, `route_on_roam` e
multipath decididos, prefixo com reendereçamento obrigatório e
rp_filter decidido, com evidência.

## Falha e retry (G4)

`dhcp_retry=unbounded-design` reprova sempre (tempestade de
broadcast), assim como `address_conflict=keep-using-design` e
`fallback=invented-address-design` — conflito se resolve
fail-closed e fallback é link-local, nunca endereço inventado.
Retry bounded exige `max_attempts` inteiro 1–10 e backoff limitado
(exponencial ou fixo); teto sem retry bounded é claim solto.
`ra_timeout_s` (null ou 5–300) sem SLAAC enabled idem.
`redact_address_log=true` é invariante: log de falha não carrega
endereço/hostname. G4 pass exige retry bounded com teto, conflito
fail-closed, fallback link-local-only e seção verified.

## Gates e estado honesto

G0 l3-inventory · G1 addressing-policy · G2 resolver-dns-policy ·
G3 routing-ra-policy · G4 failure-retry-policy · G5
flash-authorization (nunca passa offline). Gates monotônicos: pass
após pending/blocked reprova; pass exige evidência `rc=0` + sha256 +
ref relativa. `offline_percent` recalculado de G0–G4; `hw_percent`
sempre 0.

Manifesto atual (`manifest.json`): só G0 passa —
`offline_percent=20`, G1 pending, G2 blocked, G3–G4 pending, G5
blocked. Não é rede funcionando nem lease obtido no 7.3; o placar
HW não move.

## Checker fail-closed

`wifi6_checker.py` + fixtures geradas por `wifi6_gen_fixtures.py`
(2 PASS — desenho honesto e desenho completo sintético — e 67
negativos, um por regra): `flashable`/`authorizes`/`executes`
não-false (incl. `"false"` e `0`), veredito flashable, trava sem
`dhcp-lease`, kernel 6.6, chave desconhecida, G5 pass, gate pulado,
evidência sem rc/sha ou com path absoluto, G1–G4 sem fecho w5, modo
ausente/inventado/duplicado, estático fora de forbidden, privacy/DAD
desligados, SLAAC sem privacy/accept_ra, optimistic-DAD sem DAD,
verified sem o gate, DNSSEC/captive/hostname/DNS-manual inseguros,
DoT sem DNSSEC, fonte RA sem SLAAC, redação desligada/string,
forwarding enabled, prefixo ignorado, rp_filter desligado, accept_ra
sem IPv6, métrica bool/negativa/acima do teto, multipath sem
métrica ou com rp_filter strict, retry unbounded/sem teto/sem
backoff, teto sem retry ou bool/acima do teto, timeout RA sem SLAAC
ou zero, conflito keep-using, fallback inventado, score
inflado/bool, `hw_percent≠0`, endereço/hostname/SSID/DUID no
manifesto (rejeita sem ecoar o valor). Tipos estritos: bool ≠ int.

## Próximos passos (ordem)

1. Fechar w2→w3→w4→w5 (core empacotado, regdb, runtime, segurança,
   datapath) — sem isso G1–G4 desta lane ficam travados por
   construção.
2. Inventariar offline, da fonte do gen4m_6899 e do config 7.3,
   suporte real a SLAAC/privacy/DAD e ao caminho RA antes de decidir
   G1/G3 — nada de capacidade por analogia com outro SoC.
3. Decidir fonte DNS/DNSSEC/DNS cifrado/captive (G2) e retry/backoff/
   fallback fail-closed (G4) no desenho, sem endereço real em
   manifesto.
4. Janela HW futura só com OK explícito do Deivison; esta lane não
   autoriza lease, DNS, rota, sysctl, RF nem flash.

## Verificação

```sh
python3 lab/swarm/w6-73-wifi6/wifi6_checker.py            # PASS_OFFLINE gates=1/5
python3 lab/swarm/w6-73-wifi6/wifi6_checker.py --fixtures # 69/69
python3 -m unittest tests.test_swarm_w6_73_wifi6          # ≥12 testes
```

Signed-off-by: Deivinho (Muse) <deivinho@muse.ai>
